import pytest

from rag.knowledge import MAX_CHUNK_CHARS, KnowledgeBase, retrieval_tool, split


def test_split_keeps_all_text_under_the_limit():
    text = ". ".join(f"Sentence number {i}" for i in range(200))
    parts = split(text)
    assert ". ".join(parts) == text and all(len(p) <= MAX_CHUNK_CHARS for p in parts)
    assert split("") == []


def test_chunks_are_unique_and_sourced(kb):
    chunks = kb._chunks
    assert len({c.id for c in chunks}) == len(chunks)
    assert all(c.text and c.source and c.url.startswith("http") for c in chunks)


def test_filters_and_tool(kb):
    assert {e.kind for e in kb.search("python", kind="course")} == {"course"}
    uri = next(iter(kb.occupations))
    assert {e.url for e in kb.search("skills", kind="occupation", ref=uri)} == {uri}
    seen = {}
    passages = retrieval_tool(kb, seen).invoke({"query": "python"})
    assert [p["id"] for p in passages] == list(seen)


def test_index_is_reused_and_rebuilt(tmp_path, monkeypatch):
    from conftest import WordHashEmbedding

    first = KnowledgeBase(tmp_path, WordHashEmbedding())._collection.id
    assert KnowledgeBase(tmp_path, WordHashEmbedding())._collection.id == first
    monkeypatch.setattr("rag.knowledge.MAX_CHUNK_CHARS", 500)
    monkeypatch.setattr("rag.knowledge.EMBEDDING_MODEL", "other")
    assert KnowledgeBase(tmp_path, WordHashEmbedding())._collection.id != first


@pytest.fixture(scope="module")
def real_kb():
    return KnowledgeBase()


@pytest.mark.embeddings
@pytest.mark.parametrize(
    "query, kind, title",
    [
        ("cleans and interprets data to support business goals", "occupation", "data analyst"),
        ("protects networks against attacks and unauthorised access", "occupation",
         "ICT security administrator"),
        ("removing wrong or duplicate records from a dataset", "skill", "perform data cleansing"),
        ("learn to draw wireframes and test designs with users", "course", "Google UX Design"),
    ],
)
def test_retrieval_by_meaning(real_kb, query, kind, title):
    assert title in [e.title for e in real_kb.search(query, k=3, kind=kind)]


@pytest.mark.embeddings
@pytest.mark.parametrize(
    "name, label",
    [("Python", "Python (computer programming)"), ("data cleaning", "perform data cleansing"),
     ("machine learning", "utilise machine learning"), ("cybersecurity", "cyber security")],
)
def test_free_text_skills_map_to_esco(real_kb, name, label):
    assert real_kb.match_skill(name).label == label


@pytest.mark.embeddings
def test_unrelated_skill_is_not_forced_to_match(real_kb):
    assert real_kb.match_skill("horse riding") is None
