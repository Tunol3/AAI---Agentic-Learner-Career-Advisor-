"""Shared data contracts.

PROPOSAL, to be agreed with Natalia. Skills and occupations are always
identified by their ESCO URI, so results from the ESCO API, the knowledge base
and the course catalogue can be joined without comparing names.
"""

from typing import Literal

from pydantic import BaseModel, Field

Level = Literal["beginner", "intermediate", "advanced"]
LEVELS: tuple[Level, ...] = ("beginner", "intermediate", "advanced")


class EscoRef(BaseModel):
    """An ESCO skill or occupation."""

    uri: str
    label: str


class SkillGap(BaseModel):
    """A skill the target occupation needs and the learner lacks."""

    skill: EscoRef
    importance: Literal["essential", "optional"] = "essential"


class LearnerConstraints(BaseModel):
    weekly_hours: float = Field(gt=0, le=80)
    budget_eur: float = Field(default=0, ge=0, description="0 means free credentials only")
    level: Level = "beginner"
    max_weeks: int | None = Field(default=None, gt=0)


class Evidence(BaseModel):
    """A retrieved passage and where it came from."""

    id: str
    kind: Literal["occupation", "skill", "course"]
    title: str
    text: str
    source: str
    url: str
    score: float = Field(description="Cosine similarity to the query")


class CareerRecommendation(BaseModel):
    """Output of the Career Advisor, checked by the Evaluation Agent."""

    occupation: EscoRef
    match_score: float = Field(ge=0, le=1)
    reasons: list[str]
    gaps: list[SkillGap]
    evidence_ids: list[str] = []


class PlanningRequest(BaseModel):
    """Input of the Learning Planner."""

    occupation: EscoRef
    gaps: list[SkillGap] = Field(min_length=1)
    constraints: LearnerConstraints
    completed_course_ids: list[str] = []


class Microcredential(BaseModel):
    """A catalogue entry."""

    id: str
    title: str
    issuer: str
    platform: str
    url: str
    level: Level
    hours: float = Field(gt=0)
    hours_basis: str = Field(description="How the provider states the workload")
    price_eur: float | None = Field(description="0 is free, null is paid with no verified price")
    credential: str
    provider_skills: list[str] = Field(description="Skills or topics as listed by the provider")
    skills: list[EscoRef] = Field(description="ESCO skills it is mapped to by this project")
    prerequisites: list[str] = Field(default=[], description="Ids of catalogue entries")
    prerequisite_note: str = ""
    checked: str = Field(description="Date the provider page was read")


class RoadmapStep(BaseModel):
    order: int
    course_id: str
    title: str
    issuer: str
    url: str
    level: Level
    hours: float
    price_eur: float | None
    skills_covered: list[EscoRef]
    start_week: int
    end_week: int
    reason: str
    project: str = Field(description="Practical project that applies the new skills")
    milestone: str = Field(description="Observable result that shows the step is done")


class Roadmap(BaseModel):
    """Output of the Learning Planner."""

    occupation: EscoRef
    summary: str
    steps: list[RoadmapStep]
    total_hours: float
    total_weeks: int
    uncovered_gaps: list[SkillGap] = Field(description="Gaps no step addresses")
    evidence: list[Evidence] = []


class Issue(BaseModel):
    severity: Literal["error", "warning"]
    code: str
    message: str
    step: int | None = None


class EvaluationResult(BaseModel):
    """Output of the Evaluation Agent. The supervisor reruns the agent on "revise"."""

    verdict: Literal["approve", "revise"]
    issues: list[Issue] = []
    feedback: str = Field(description="Instructions for the agent that must revise its output")
