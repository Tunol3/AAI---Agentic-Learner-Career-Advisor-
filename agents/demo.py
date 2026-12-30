"""Run the Learning Planner and Evaluation Agent on a sample learner.

    python -m agents.demo            uses the model set in .env
    python -m agents.demo --offline  rule-based plan, no model
"""

import argparse

from mcp.server import MCPServer

from agents.evaluator import EvaluationAgent
from agents.learning_planner import LearningPlanner, assemble_roadmap, baseline_draft
from agents.llm import get_chat_model
from mcp_server.course_service import default_catalogue
from mcp_server.course_tools import mcp_caller, register
from models.schemas import EscoRef, LearnerConstraints, PlanningRequest, SkillGap
from rag.knowledge import KnowledgeBase

MAX_REVISIONS = 2


def sample_request(kb: KnowledgeBase) -> PlanningRequest:
    """A beginner aiming at data analyst who already knows some statistics."""
    occupation = next(o for o in kb.occupations.values() if o["label"] == "data analyst")
    known = {"statistics", "execute analytical mathematical calculations"}
    gaps = [
        SkillGap(skill=skill)
        for uri in occupation["essential_skills"]
        if (skill := kb.skills.resolve(uri)).label not in known
    ]
    return PlanningRequest(
        occupation=EscoRef(uri=occupation["uri"], label=occupation["label"]),
        gaps=gaps,
        constraints=LearnerConstraints(weekly_hours=8, budget_eur=0, max_weeks=16),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    offline = parser.parse_args().offline

    kb, catalogue = KnowledgeBase(), default_catalogue()
    request = sample_request(kb)
    llm = None if offline else get_chat_model()
    evaluator = EvaluationAgent(llm, kb)

    if offline:
        evidence = kb.search(request.occupation.label, k=3, kind="occupation")
        draft = baseline_draft(request, catalogue)
        roadmap = assemble_roadmap(draft, request, catalogue, evidence)
        result = evaluator.evaluate_roadmap(roadmap, request)
    else:
        server = MCPServer("Course catalogue demo")
        register(server)
        planner = LearningPlanner(llm, kb, mcp_caller(server))
        roadmap = planner.run(request)
        result = evaluator.evaluate_roadmap(roadmap, request)
        for _ in range(MAX_REVISIONS):
            if result.verdict == "approve":
                break
            print("Revising:", result.feedback)
            roadmap = planner.run(request, roadmap, result)
            result = evaluator.evaluate_roadmap(roadmap, request)

    print(f"\n{roadmap.occupation.label}: {roadmap.total_hours:g} h, {roadmap.total_weeks} weeks")
    print(roadmap.summary)
    for s in roadmap.steps:
        price = "free" if s.price_eur == 0 else "price not verified"
        print(f"\n{s.order}. {s.title} ({s.issuer}), weeks {s.start_week}-{s.end_week}, "
              f"{s.hours:g} h, {price}\n   {s.url}")
        print("   Skills:", ", ".join(k.label for k in s.skills_covered))
        print("   Why:", s.reason, "\n   Project:", s.project, "\n   Milestone:", s.milestone)
    print("\nNot covered:", ", ".join(g.skill.label for g in roadmap.uncovered_gaps) or "nothing")
    print(f"Evaluation: {result.verdict}. {result.feedback}")
    for issue in result.issues:
        print(f"  [{issue.severity}] {issue.message}")


if __name__ == "__main__":
    main()
