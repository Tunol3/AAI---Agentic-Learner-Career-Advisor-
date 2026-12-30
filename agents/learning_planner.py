"""Learning Planner Agent: skill gaps in, roadmap of microcredentials out.

The model chooses the credentials, their order, the projects and the milestones.
Hours, prices, links, skills and weeks are filled in by code from the catalogue,
so the model cannot get them wrong.
"""

import json
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from mcp_server.course_service import CourseCatalogue, affordable, default_catalogue
from mcp_server.course_tools import ToolCaller
from models.schemas import (
    EvaluationResult, Evidence, Level, PlanningRequest, Roadmap, RoadmapStep,
)
from rag.knowledge import KnowledgeBase, retrieval_tool
from tools.learning_tools import calculate_schedule, validate_roadmap

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "learning_planner.md"
MAX_TURNS = 16


class PlanningError(RuntimeError):
    """The model did not produce a usable roadmap."""


class DraftStep(BaseModel):
    course_id: str = Field(description="Id returned by search_courses")
    reason: str
    project: str
    milestone: str


class RoadmapDraft(BaseModel):
    summary: str
    steps: list[DraftStep] = Field(min_length=1)


def assemble_roadmap(
    draft: RoadmapDraft,
    request: PlanningRequest,
    catalogue: CourseCatalogue,
    evidence: list[Evidence],
) -> Roadmap:
    """Complete a draft with catalogue facts and dates. Raises KeyError for unknown ids."""
    courses = [catalogue.courses[s.course_id] for s in draft.steps]
    weeks = calculate_schedule([c.hours for c in courses], request.constraints.weekly_hours)
    gaps = {g.skill.uri: g for g in request.gaps}
    steps = [
        RoadmapStep(
            order=order,
            course_id=c.id,
            **c.model_dump(include={"title", "issuer", "url", "level", "hours", "price_eur"}),
            skills_covered=[s for s in c.skills if s.uri in gaps],
            start_week=start,
            end_week=end,
            reason=d.reason,
            project=d.project,
            milestone=d.milestone,
        )
        for order, (d, c, (start, end)) in enumerate(
            zip(draft.steps, courses, weeks, strict=True), start=1
        )
    ]
    covered = {s.uri for step in steps for s in step.skills_covered}
    return Roadmap(
        occupation=request.occupation,
        summary=draft.summary,
        steps=steps,
        total_hours=round(sum(c.hours for c in courses), 1),
        total_weeks=weeks[-1][1],
        uncovered_gaps=[g for uri, g in gaps.items() if uri not in covered],
        evidence=evidence,
    )


class LearningPlanner:
    def __init__(
        self,
        llm: BaseChatModel,
        kb: KnowledgeBase,
        call_course_tool: ToolCaller,
        catalogue: CourseCatalogue | None = None,
    ):
        """call_course_tool reaches the MCP server, e.g. course_tools.mcp_caller(target)."""
        self.llm = llm
        self.kb = kb
        self.call_course_tool = call_course_tool
        self.catalogue = catalogue or default_catalogue()

    def run(
        self,
        request: PlanningRequest,
        previous: Roadmap | None = None,
        feedback: EvaluationResult | None = None,
    ) -> Roadmap:
        """Create a roadmap, or revise `previous` according to `feedback`."""
        evidence = {
            e.id: e for e in self.kb.search(request.occupation.label, k=3, kind="occupation")
        }
        best: list[Roadmap] = []  # last assembled roadmap, even if it has problems
        tools = {t.name: t for t in self._tools(request, evidence, best)}
        model = self.llm.bind_tools(list(tools.values()))
        messages: list[BaseMessage] = [
            SystemMessage(PROMPT.read_text(encoding="utf-8")),
            HumanMessage(self._task(request, list(evidence.values()), previous, feedback)),
        ]
        for _ in range(MAX_TURNS):
            answer = model.invoke(messages)
            messages.append(answer)
            if not answer.tool_calls:
                messages.append(HumanMessage("Call submit_roadmap to finish."))
                continue
            for call in answer.tool_calls:
                result = self._call(tools, call["name"], call["args"])
                messages.append(ToolMessage(json.dumps(result, ensure_ascii=False),
                                            tool_call_id=call["id"]))
                if call["name"] == "submit_roadmap" and result == {"accepted": True}:
                    return best[-1]
        if best:
            return best[-1]  # the Evaluation Agent reports what is still wrong
        raise PlanningError(f"No roadmap after {MAX_TURNS} turns")

    @staticmethod
    def _call(tools: dict[str, BaseTool], name: str, args: dict[str, Any]) -> Any:
        """Run a tool; report failures to the model so it can correct the call."""
        if name not in tools:
            return {"error": f"Unknown tool {name}"}
        try:
            return tools[name].invoke(args)
        except Exception as error:  # noqa: BLE001
            return {"error": f"{type(error).__name__}: {error}"}

    def _tools(
        self, request: PlanningRequest, evidence: dict[str, Evidence], best: list[Roadmap]
    ) -> list[BaseTool]:
        @tool
        def search_courses(
            skill: str,
            max_level: Level | None = None,
            budget_eur: float | None = None,
            only_ready: bool = False,
        ) -> dict:
            """Search microcredentials that teach one skill, given as an ESCO URI or name.

            budget_eur=0 returns free ones only. only_ready drops those with
            prerequisites the learner has not completed.
            """
            return self.call_course_tool("search_courses", {
                "skill": skill, "max_level": max_level, "budget_eur": budget_eur,
                "completed": request.completed_course_ids, "only_ready": only_ready,
            })

        @tool
        def get_course_details(course_id: str) -> dict:
            """Full record of one microcredential."""
            return self.call_course_tool("get_course_details", {"course_id": course_id})

        @tool(args_schema=RoadmapDraft)
        def submit_roadmap(summary: str, steps: list[DraftStep]) -> dict:
            """Submit the finished roadmap, with steps in learning order."""
            draft = RoadmapDraft(summary=summary, steps=steps)
            unknown = [s.course_id for s in draft.steps if self.catalogue.get(s.course_id) is None]
            if unknown:
                return {"accepted": False, "problems": [f"Unknown course ids: {unknown}"]}
            roadmap = assemble_roadmap(draft, request, self.catalogue, list(evidence.values()))
            best.append(roadmap)
            errors = [i.message for i in validate_roadmap(roadmap, request, self.catalogue)
                      if i.severity == "error"]
            return {"accepted": False, "problems": errors} if errors else {"accepted": True}

        return [search_courses, get_course_details,
                retrieval_tool(self.kb, seen=evidence), submit_roadmap]

    @staticmethod
    def _task(
        request: PlanningRequest,
        evidence: list[Evidence],
        previous: Roadmap | None,
        feedback: EvaluationResult | None,
    ) -> str:
        parts = [
            "Request:\n" + request.model_dump_json(indent=1),
            "Retrieved passages:\n" + "\n".join(f"[{e.id}] {e.text}" for e in evidence),
        ]
        if previous:
            parts.append("Previous roadmap:\n" + previous.model_dump_json(exclude={"evidence"}))
        if feedback:
            parts.append("Evaluator feedback:\n" + feedback.model_dump_json())
        return "\n\n".join(parts)


def baseline_draft(request: PlanningRequest, catalogue: CourseCatalogue) -> RoadmapDraft:
    """Rule-based plan without a language model, for offline demos and as a comparison.

    Repeatedly adds the credential that closes the most essential gaps per hour,
    together with its missing prerequisites, while the constraints allow it.
    """
    limits = request.constraints
    open_gaps = {g.skill.uri for g in request.gaps if g.importance == "essential"}
    capacity = limits.max_weeks * limits.weekly_hours if limits.max_weeks else float("inf")
    chosen: list[str] = []
    done = set(request.completed_course_ids)

    def with_prerequisites(course_id: str) -> list[str]:
        if course_id in done:
            return []
        needed = [p for q in catalogue.courses[course_id].prerequisites
                  for p in with_prerequisites(q)]
        return list(dict.fromkeys([*needed, course_id]))

    while open_gaps:
        options = []
        for course_id in catalogue.courses.keys() - done:
            bundle = [catalogue.courses[c] for c in with_prerequisites(course_id)]
            hours = sum(c.hours for c in bundle)
            gain = len(open_gaps & {s.uri for c in bundle for s in c.skills})
            if gain and hours <= capacity and all(affordable(c, limits.budget_eur) for c in bundle):
                options.append((-gain / hours, course_id, bundle))
        if not options:
            break
        for course in min(options, key=lambda o: o[:2])[2]:
            chosen.append(course.id)
            done.add(course.id)
            capacity -= course.hours
            open_gaps -= {s.uri for s in course.skills}
    if not chosen:
        raise PlanningError("No microcredential fits the gaps and constraints")
    return RoadmapDraft(
        summary=f"Rule-based roadmap towards {request.occupation.label}.",
        steps=[
            DraftStep(
                course_id=c,
                reason="Closes the most remaining essential gaps per hour, or is a prerequisite.",
                project="Apply the topics of this credential to a small project of your own.",
                milestone=f"Earn: {catalogue.courses[c].title}.",
            )
            for c in chosen
        ],
    )
