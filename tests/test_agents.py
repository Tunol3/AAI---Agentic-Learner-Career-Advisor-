"""Agent behaviour with a scripted model. These do not measure answer quality."""

import pytest
from conftest import ScriptedModel, tool_call
from mcp.server import MCPServer

from agents.evaluator import EvaluationAgent, Judgement
from agents.learning_planner import LearningPlanner, PlanningError
from mcp_server.course_tools import mcp_caller, register
from models.schemas import CareerRecommendation, EvaluationResult, Issue, SkillGap


def step(course_id):
    return {"course_id": course_id, "reason": "r", "project": "p", "milestone": "m"}


def submit(*course_ids):
    return tool_call("submit_roadmap", summary="s", steps=[step(c) for c in course_ids])


@pytest.fixture
def planner(kb):
    server = MCPServer("test")
    register(server)

    def make(*script):
        return LearningPlanner(ScriptedModel(script=list(script), seen=[]), kb, mcp_caller(server))

    return make


def test_planner_searches_over_mcp_and_fills_in_facts(planner, make_request):
    p = planner(
        tool_call("search_courses", skill="perform data cleansing", budget_eur=0),
        tool_call("retrieve_career_knowledge", query="data cleansing", kind="skill"),
        submit("kaggle-python", "kaggle-pandas"),
    )
    plan = p.run(make_request("perform data cleansing"))
    assert [s.hours for s in plan.steps] == [5, 4]
    assert plan.steps[1].url == "https://www.kaggle.com/learn/pandas"
    assert {"occupation", "skill"} <= {e.kind for e in plan.evidence}
    assert "kaggle-pandas" in p.llm.seen[1][-1].content  # MCP result reached the model


def test_planner_returns_problems_to_the_model(planner, make_request):
    p = planner(submit("invented"), submit("kaggle-pandas"), submit("kaggle-python", "kaggle-pandas"))
    plan = p.run(make_request("perform data cleansing"))
    assert len(plan.steps) == 2
    assert "Unknown course ids" in p.llm.seen[1][-1].content
    assert "needs kaggle-python first" in p.llm.seen[2][-1].content


def test_planner_survives_bad_tool_calls(planner, make_request):
    p = planner(tool_call("no_such_tool"), tool_call("submit_roadmap", summary="s"),
                submit("cisco-data-analytics-essentials"))
    assert p.run(make_request("statistics")).steps
    assert "error" in p.llm.seen[1][-1].content and "error" in p.llm.seen[2][-1].content


def test_planner_stops(planner, make_request, monkeypatch):
    monkeypatch.setattr("agents.learning_planner.MAX_TURNS", 2)
    with pytest.raises(PlanningError):
        planner(submit("invented"), submit("invented")).run(make_request("statistics"))


def test_revision_receives_roadmap_and_feedback(planner, make_request):
    request = make_request("statistics")
    first = planner(submit("cisco-data-analytics-essentials")).run(request)
    p = planner(submit("cisco-data-analytics-essentials"))
    p.run(request, first, EvaluationResult(verdict="revise", feedback="Use a sales dataset."))
    task = p.llm.seen[0][1].content
    assert "Use a sales dataset." in task and "Previous roadmap" in task


@pytest.fixture
def plan_and_request(planner, make_request):
    request = make_request("statistics")
    return planner(submit("cisco-data-analytics-essentials")).run(request), request


def judge(kb, *answers):
    return EvaluationAgent(ScriptedModel(script=list(answers), seen=[]), kb)


def test_evaluator_approves_or_rejects_with_the_model(kb, plan_and_request):
    assert judge(kb, Judgement(issues=[], feedback="ok")).evaluate_roadmap(
        *plan_and_request).verdict == "approve"
    bad = Issue(severity="error", code="relevance", message="Project is generic.", step=1)
    result = judge(kb, Judgement(issues=[bad], feedback="Change it.")).evaluate_roadmap(
        *plan_and_request)
    assert result.verdict == "revise" and result.feedback == "Change it."


def test_evaluator_rejects_broken_facts_without_asking_the_model(kb, plan_and_request):
    plan, request = plan_and_request
    plan = plan.model_copy(update={"steps": []})
    result = judge(kb).evaluate_roadmap(plan, request)
    assert result.verdict == "revise" and "no steps" in result.feedback


def test_evaluator_checks_recommendations(kb, make_request):
    occupation = make_request("statistics").occupation
    evidence = kb.search("data analyst", k=1, kind="occupation")[0].id
    good = CareerRecommendation(
        occupation=occupation, match_score=0.7, reasons=["r"], evidence_ids=[evidence],
        gaps=[SkillGap(skill=kb.skills.by_label("statistics"))])
    ok = Judgement(issues=[], feedback="ok")
    assert judge(kb, ok).evaluate_recommendation(good).verdict == "approve"
    wrong = [SkillGap(skill=kb.skills.by_label("Haskell"))]
    for change in ({"evidence_ids": []}, {"evidence_ids": ["fake"]}, {"gaps": wrong}):
        assert judge(kb).evaluate_recommendation(
            good.model_copy(update=change)).verdict == "revise"
