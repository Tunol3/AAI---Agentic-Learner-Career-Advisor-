"""Learning schedule calculation and roadmap constraint validation."""

import math

from mcp_server.course_service import CourseCatalogue, affordable
from models.schemas import LEVELS, Issue, PlanningRequest, Roadmap


def calculate_schedule(hours: list[float], weekly_hours: float) -> list[tuple[int, int]]:
    """Place activities one after another; return (start_week, end_week) for each.

    Weeks count from 1. An activity starts in the week the previous one ends if
    that week still has free hours.
    """
    if weekly_hours <= 0:
        raise ValueError("weekly_hours must be positive")
    if any(h <= 0 for h in hours):
        raise ValueError("every activity needs a positive number of hours")
    weeks, used = [], 0.0
    for h in hours:
        # The epsilon keeps float noise from spilling into an extra week.
        start = math.floor(used / weekly_hours + 1e-9) + 1
        used += h
        weeks.append((start, max(start, math.ceil(used / weekly_hours - 1e-9))))
    return weeks


def validate_roadmap(
    roadmap: Roadmap, request: PlanningRequest, catalogue: CourseCatalogue
) -> list[Issue]:
    """Check a roadmap against the catalogue and the learner's constraints."""
    issues: list[Issue] = []

    def add(severity: str, code: str, message: str, step: int | None = None) -> None:
        issues.append(Issue(severity=severity, code=code, message=message, step=step))

    limits = request.constraints
    gap_uris = {g.skill.uri for g in request.gaps}
    completed = set(request.completed_course_ids)
    done = set(completed)
    covered: set[str] = set()

    if not roadmap.steps:
        add("error", "empty", "The roadmap has no steps.")

    for step in roadmap.steps:
        course = catalogue.get(step.course_id)
        if course is None:
            add("error", "unknown_course", f"{step.course_id} is not in the catalogue.", step.order)
            continue
        if course.id in completed:
            add("error", "already_completed", f"{course.id} is already completed.", step.order)
        elif course.id in done:
            add("error", "duplicate", f"{course.id} appears twice.", step.order)
        missing = [p for p in course.prerequisites if p not in done]
        if missing:
            add("error", "prerequisite_order",
                f"{course.id} needs {', '.join(missing)} first.", step.order)
        if not affordable(course, limits.budget_eur):
            add("error", "over_budget", f"{course.id} does not fit the budget.", step.order)
        elif course.price_eur is None:
            add("warning", "price_unknown",
                f"{course.id} is paid; check its price before enrolling.", step.order)
        if (step.hours, step.url, step.level) != (course.hours, course.url, course.level):
            add("error", "catalogue_mismatch",
                f"{course.id} differs from its catalogue record.", step.order)
        taught = {s.uri for s in course.skills}
        claimed = {s.uri for s in step.skills_covered}
        if claimed - taught:
            add("error", "unsupported_skill",
                f"{course.id} does not teach every skill claimed for it.", step.order)
        if not taught & gap_uris and not _is_prerequisite(course.id, roadmap, catalogue):
            add("error", "irrelevant", f"{course.id} closes none of the skill gaps.", step.order)
        if LEVELS.index(course.level) > LEVELS.index(limits.level) + 1:
            add("warning", "level_jump",
                f"{course.id} is {course.level}, far above the learner's level.", step.order)
        covered |= claimed & taught
        done.add(course.id)

    prices = [catalogue.get(s.course_id).price_eur or 0
              for s in roadmap.steps if catalogue.get(s.course_id)]
    if sum(prices) > limits.budget_eur:
        add("error", "over_budget", "The known prices add up to more than the budget.")

    if roadmap.steps and all(s.hours > 0 for s in roadmap.steps):
        expected = calculate_schedule([s.hours for s in roadmap.steps], limits.weekly_hours)
        if expected != [(s.start_week, s.end_week) for s in roadmap.steps]:
            add("error", "weekly_limit",
                f"The weeks do not match a load of {limits.weekly_hours:g} hours per week.")
        weeks = expected[-1][1]
        if limits.max_weeks and weeks > limits.max_weeks:
            add("error", "too_long",
                f"The roadmap takes {weeks} weeks; the learner has {limits.max_weeks}.")

    reported = {g.skill.uri for g in roadmap.uncovered_gaps}
    if reported != gap_uris - covered:
        add("error", "gap_report", "uncovered_gaps does not match what the steps cover.")
    for gap in request.gaps:
        if gap.skill.uri in covered:
            continue
        options = catalogue.search(
            gap.skill.uri, budget_eur=limits.budget_eur, completed=request.completed_course_ids
        )
        hint = f" Options: {', '.join(c.id for c in options[:3])}." if options else (
            " No microcredential in the catalogue fits it.")
        add("warning", "uncovered_gap",
            f"{gap.importance.capitalize()} skill not covered: {gap.skill.label}.{hint}")
    return issues


def _is_prerequisite(course_id: str, roadmap: Roadmap, catalogue: CourseCatalogue) -> bool:
    courses = (catalogue.get(s.course_id) for s in roadmap.steps)
    return any(course_id in c.prerequisites for c in courses if c)
