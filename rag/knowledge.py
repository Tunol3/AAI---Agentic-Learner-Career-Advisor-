"""Knowledge base: chunk the ESCO and catalogue records, index them in ChromaDB
and retrieve passages with their source.

Build or refresh the index:  python -m rag.knowledge
"""

import hashlib
import json
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.api.types import EmbeddingFunction
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from langchain_core.tools import BaseTool, tool

from mcp_server.course_service import CourseCatalogue, default_catalogue
from models.schemas import EscoRef, Evidence
from rag.skills import SkillIndex, default_skill_index

ROOT = Path(__file__).resolve().parents[1]
OCCUPATIONS_FILE = ROOT / "data" / "occupations" / "occupations.json"
COLLECTION = "career_knowledge"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
MAX_CHUNK_CHARS = 900  # the embedding model reads at most 256 word pieces


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    kind: str
    title: str
    source: str
    url: str
    ref: str  # ESCO URI or course id the chunk describes


def split(text: str, limit: int = MAX_CHUNK_CHARS, separator: str = ". ") -> list[str]:
    """Split on a separator so that parts stay under the limit where possible."""
    parts, current = [], ""
    for piece in text.split(separator):
        joined = f"{current}{separator}{piece}" if current else piece
        if current and len(joined) > limit:
            parts.append(current)
            current = piece
        else:
            current = joined
    return [*parts, current] if current else parts


def build_chunks(
    occupations: list[dict], skills: SkillIndex, catalogue: CourseCatalogue
) -> Iterator[Chunk]:
    def numbered(prefix: str, heading: str, texts: list[str], **meta) -> Iterator[Chunk]:
        for i, text in enumerate(texts):
            # The heading is repeated so every chunk names what it is about.
            yield Chunk(id=f"{prefix}#{i}", text=f"{heading}: {text}", **meta)

    for o in occupations:
        meta = dict(kind="occupation", title=o["label"], source="ESCO", url=o["uri"], ref=o["uri"])
        yield from numbered(f"{o['uri']}/about", o["label"], split(o["description"]), **meta)
        for need in ("essential", "optional"):
            labels = "; ".join(skills.records[u]["label"] for u in o[f"{need}_skills"])
            yield from numbered(f"{o['uri']}/{need}", f"{need.capitalize()} skills of a {o['label']}",
                                split(labels, separator="; "), **meta)
    for s in skills.records.values():
        names = ", ".join(s["alt_labels"][:8])
        text = f"{s['description']} Also called: {names}" if names else s["description"]
        yield from numbered(s["uri"], s["label"], split(text), kind="skill", title=s["label"],
                            source="ESCO", url=s["uri"], ref=s["uri"])
    for c in catalogue.courses.values():
        text = (f"{c.level} {c.credential} from {c.issuer}, {c.hours:g} hours. "
                f"Topics: {', '.join(c.provider_skills)}. "
                f"ESCO skills: {', '.join(s.label for s in c.skills)}. {c.prerequisite_note}")
        yield from numbered(c.id, c.title, split(text), kind="course", title=c.title,
                            source=c.platform, url=c.url, ref=c.id)


class KnowledgeBase:
    def __init__(self, path: Path | None = None, embedding: EmbeddingFunction | None = None):
        """Open the index, rebuilding it when the data or the model has changed."""
        self.skills = default_skill_index()
        self.occupations = {
            o["uri"]: o
            for o in json.loads(OCCUPATIONS_FILE.read_text(encoding="utf-8"))["records"]
        }
        self._chunks = list(
            build_chunks(list(self.occupations.values()), self.skills, default_catalogue())
        )
        embedding = embedding or SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)
        content = json.dumps([vars(c) for c in self._chunks], sort_keys=True) + embedding.name()
        self.fingerprint = hashlib.sha256((content + EMBEDDING_MODEL).encode()).hexdigest()

        path = path or Path(os.getenv("CHROMA_PATH", ROOT / ".chroma"))
        client = chromadb.PersistentClient(path=str(path))
        existing = {c.name for c in client.list_collections()}
        if COLLECTION in existing:
            self._collection = client.get_collection(COLLECTION, embedding_function=embedding)
            complete = self._collection.count() == len(self._chunks)
            if complete and self._collection.metadata.get("fingerprint") == self.fingerprint:
                return
            client.delete_collection(COLLECTION)
        self._collection = client.create_collection(
            COLLECTION,
            embedding_function=embedding,
            metadata={"fingerprint": self.fingerprint},
            configuration={"hnsw": {"space": "cosine"}},
        )
        self._collection.add(
            ids=[c.id for c in self._chunks],
            documents=[c.text for c in self._chunks],
            metadatas=[
                {"kind": c.kind, "title": c.title, "source": c.source, "url": c.url, "ref": c.ref}
                for c in self._chunks
            ],
        )

    def __len__(self) -> int:
        return len(self._chunks)

    def search(
        self, query: str, k: int = 5, kind: str | None = None, ref: str | None = None
    ) -> list[Evidence]:
        """Passages closest in meaning to the query, best first.

        kind: "occupation", "skill" or "course". ref: one ESCO URI or course id.
        """
        filters = [{key: value} for key, value in (("kind", kind), ("ref", ref)) if value]
        where = {"$and": filters} if len(filters) > 1 else (filters[0] if filters else None)
        found = self._collection.query(query_texts=[query], n_results=k, where=where)
        rows = zip(found["ids"][0], found["documents"][0], found["metadatas"][0],
                   found["distances"][0], strict=True)
        return [
            Evidence(id=id_, kind=meta["kind"], title=meta["title"], text=text,
                     source=meta["source"], url=meta["url"], score=round(1 - distance, 3))
            for id_, text, meta, distance in rows
        ]

    def evidence_exists(self, evidence_id: str) -> bool:
        return any(c.id == evidence_id for c in self._chunks)

    def match_skill(self, name: str, min_score: float = 0.55) -> EscoRef | None:
        """Map a free-text skill to ESCO: by name first, then by meaning."""
        if exact := self.skills.resolve(name):
            return exact
        best = self.search(name, k=1, kind="skill")
        if best and best[0].score >= min_score:
            return self.skills.resolve(best[0].url)
        return None


def retrieval_tool(kb: KnowledgeBase, seen: dict[str, Evidence] | None = None) -> BaseTool:
    """LangChain tool for the Career Advisor and the Learning Planner.

    Pass a dict as `seen` to collect every passage the agent was shown, by id.
    """

    @tool
    def retrieve_career_knowledge(query: str, kind: str | None = None) -> list[dict]:
        """Search ESCO occupations and skills and the microcredential catalogue by meaning.

        kind narrows the search to "occupation", "skill" or "course". Every
        passage has an id and a url to cite.
        """
        if kind not in ("occupation", "skill", "course"):
            kind = None
        passages = kb.search(query, kind=kind)
        if seen is not None:
            seen.update((p.id, p) for p in passages)
        return [p.model_dump() for p in passages]

    return retrieve_career_knowledge


if __name__ == "__main__":
    base = KnowledgeBase()
    print(f"{len(base)} chunks indexed")
