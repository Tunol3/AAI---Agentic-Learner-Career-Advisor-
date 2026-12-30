import pytest

from agents.evaluator import Judgement
from agents.learning_planner import LearningPlanner
from agents.llm import get_chat_model


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setattr("agents.llm.load_dotenv", lambda *_: None)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("GEMINI_API_KEY", "placeholder")


def test_gemini_accepts_the_agent_schemas(kb, catalogue, make_request):
    """Builds the requests without sending them."""
    model = get_chat_model()
    planner = LearningPlanner(model, kb, lambda name, args: {}, catalogue)
    bound = model.bind_tools(planner._tools(make_request("statistics"), {}, []))
    assert "submit_roadmap" in str(bound.kwargs)
    model.with_structured_output(Judgement, method="function_calling")


@pytest.mark.parametrize("name", ["LLM_PROVIDER", "LLM_MODEL", "GEMINI_API_KEY"])
def test_missing_setting_is_reported(monkeypatch, name):
    monkeypatch.delenv(name)
    with pytest.raises(RuntimeError, match=name):
        get_chat_model()
