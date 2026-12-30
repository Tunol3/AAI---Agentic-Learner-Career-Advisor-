import re
import zlib

import numpy as np
import pytest
from chromadb.api.types import EmbeddingFunction
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda

from mcp_server.course_service import default_catalogue
from models.schemas import EscoRef, LearnerConstraints, PlanningRequest, SkillGap
from rag.knowledge import KnowledgeBase


class WordHashEmbedding(EmbeddingFunction):
    """Fast stand-in for the embedding model: hashed word counts."""

    def __init__(self):
        pass

    def __call__(self, input):
        vectors = []
        for text in input:
            v = np.full(256, 1e-3, dtype=np.float32)
            for word in re.findall(r"\w+", text.lower()):
                v[zlib.crc32(word.encode()) % 256] += 1
            vectors.append(v)
        return vectors

    @staticmethod
    def name():
        return "word-hash"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return WordHashEmbedding()


class ScriptedModel(BaseChatModel):
    """Chat model that replays prepared answers and records what it was sent."""

    script: list = []
    seen: list = []

    @property
    def _llm_type(self):
        return "scripted"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(list(messages))
        return ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])

    def bind_tools(self, tools, **kwargs):
        return self

    def with_structured_output(self, schema, **kwargs):
        def answer(messages):
            self.seen.append(list(messages))
            return self.script.pop(0)

        return RunnableLambda(answer)


def tool_call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


@pytest.fixture(scope="session")
def catalogue():
    return default_catalogue()


@pytest.fixture(scope="session")
def kb(tmp_path_factory):
    return KnowledgeBase(tmp_path_factory.mktemp("chroma"), WordHashEmbedding())


@pytest.fixture
def make_request(kb):
    def make(*skills, completed=(), **constraints):
        occupation = next(o for o in kb.occupations.values() if o["label"] == "data analyst")
        return PlanningRequest(
            occupation=EscoRef(uri=occupation["uri"], label=occupation["label"]),
            gaps=[SkillGap(skill=kb.skills.by_label(s)) for s in skills],
            constraints=LearnerConstraints(**({"weekly_hours": 10} | constraints)),
            completed_course_ids=list(completed),
        )

    return make
