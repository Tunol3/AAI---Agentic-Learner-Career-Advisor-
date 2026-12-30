"""Evaluation Agent: approve a result or send it back with feedback.

Fixed rules check facts and constraints first. The model judges evidence,
relevance and feasibility only when those checks pass.
"""

from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from mcp_server.course_service import CourseCatalogue, default_catalogue
from models.schemas import (
    CareerRecommendation, EvaluationResult, Issue, PlanningRequest, Roadmap,
)
from rag.knowledge import KnowledgeBase
from tools.learning_tools import validate_roadmap

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "evaluator.md"


class Judgement(BaseModel):
    """Assessment of the work."""

    issues: list[Issue] = Field(description="Empty when nothing is wrong")
    feedback: str


class EvaluationAgent:
    def __init__(
        self,
        llm: BaseChatModel | None,
        kb: KnowledgeBase,
        catalogue: CourseCatalogue | None = None,
    ):
        """With llm=None only the fixed rules run."""
        self.llm = llm
        self.kb = kb
        self.catalogue = catalogue or default_catalogue()

    def evaluate_roadmap(self, roadmap: Roadmap, request: PlanningRequest) -> EvaluationResult:
        issues = validate_roadmap(roadmap, request, self.catalogue)
        issues += self._check_evidence([e.id for e in roadmap.evidence])
        records = [c.model_dump_json(exclude={"checked"}) for s in roadmap.steps
                   if (c := self.catalogue.get(s.course_id))]
        return self._judge(
            issues,
            "Learning request:\n" + request.model_dump_json(),
            "Roadmap to judge:\n" + roadmap.model_dump_json(),
            "Catalogue records:\n" + "\n".join(records),
        )

    def evaluate_recommendation(self, recommendation: CareerRecommendation) -> EvaluationResult:
        issues = self._check_evidence(recommendation.evidence_ids)
        if not recommendation.evidence_ids:
            issues.append(Issue(severity="error", code="no_evidence",
                                message="The recommendation cites no retrieved passage."))
        occupation = self.kb.occupations.get(recommendation.occupation.uri)
        passages = []
        if occupation is None:
            issues.append(Issue(
                severity="warning", code="occupation_not_indexed",
                message=f"{recommendation.occupation.label} is not in the knowledge base, "
                        "so its skills could not be checked."))
        else:
            passages = self.kb.search(occupation["label"], k=5, ref=occupation["uri"])
            for gap in recommendation.gaps:
                if gap.skill.uri not in occupation[f"{gap.importance}_skills"]:
                    issues.append(Issue(
                        severity="error", code="wrong_gap",
                        message=f"ESCO does not list {gap.skill.label} as an {gap.importance} "
                                f"skill of {occupation['label']}."))
        return self._judge(
            issues,
            "Career recommendation to judge:\n" + recommendation.model_dump_json(),
            "Retrieved passages:\n" + "\n".join(f"[{p.id}] {p.text}" for p in passages),
        )

    def _check_evidence(self, ids: list[str]) -> list[Issue]:
        return [
            Issue(severity="error", code="unknown_evidence",
                  message=f"Evidence {i} is not in the knowledge base.")
            for i in ids if not self.kb.evidence_exists(i)
        ]

    def _judge(self, issues: list[Issue], *material: str) -> EvaluationResult:
        errors = [i for i in issues if i.severity == "error"]
        if errors:
            return EvaluationResult(verdict="revise", issues=issues,
                                    feedback="Fix: " + " ".join(i.message for i in errors))
        if self.llm is None:
            return EvaluationResult(verdict="approve", issues=issues,
                                    feedback="Passed the fixed rules; no model judged it.")
        checks = "Automatic checks:\n" + ("\n".join(i.message for i in issues) or "No findings.")
        judge = self.llm.with_structured_output(Judgement, method="function_calling")
        judgement = judge.invoke([
            SystemMessage(PROMPT.read_text(encoding="utf-8")),
            HumanMessage("\n\n".join([*material, checks])),
        ])
        if judgement is None:
            raise RuntimeError("The model returned no judgement")
        rejected = any(i.severity == "error" for i in judgement.issues)
        return EvaluationResult(verdict="revise" if rejected else "approve",
                                issues=issues + judgement.issues, feedback=judgement.feedback)
