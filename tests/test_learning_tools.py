import pytest

from agents.learning_planner import DraftStep, RoadmapDraft, assemble_roadmap, baseline_draft
from tools.learning_tools import calculate_schedule, validate_roadmap


@pytest.mark.parametrize(
    "hours, weekly, expected",
    [
        ([5, 4, 3], 8, [(1, 1), (1, 2), (2, 2)]),
        ([10, 10], 10, [(1, 1), (2, 2)]),
        ([25], 10, [(1, 3)]),
        ([0.1] * 10 + [1], 1, [(1, 1)] * 10 + [(2, 2)]),
        ([], 5, []),
    ],
)
def test_schedule(hours, weekly, expected):
    assert calculate_schedule(hours, weekly) == expected


@pytest.mark.parametrize("hours, weekly", [([1], 0), ([0], 5), ([-1], 5)])
def test_schedule_rejects_bad_input(hours, weekly):
    with pytest.raises(ValueError):
        calculate_schedule(hours, weekly)


def roadmap(catalogue, request, *course_ids):
    steps = [DraftStep(course_id=c, reason="r", project="p", milestone="m") for c in course_ids]
    return assemble_roadmap(RoadmapDraft(summary="s", steps=steps), request, catalogue, [])


def codes(issues, severity="error"):
    return {i.code for i in issues if i.severity == severity}


def test_valid_roadmap_has_no_errors(catalogue, make_request):
    request = make_request("perform data cleansing", "statistics")
    plan = roadmap(catalogue, request, "kaggle-python", "kaggle-pandas",
                   "cisco-data-analytics-essentials")
    assert codes(validate_roadmap(plan, request, catalogue)) == set()
    assert plan.uncovered_gaps == [] and plan.total_hours == 39 and plan.total_weeks == 4


@pytest.mark.parametrize(
    "courses, constraints, code",
    [
        (["kaggle-pandas"], {}, "prerequisite_order"),
        (["kaggle-pandas", "kaggle-python"], {}, "prerequisite_order"),
        (["cisco-data-analytics-essentials"] * 2, {}, "duplicate"),
        (["google-data-analytics"], {}, "over_budget"),
        (["cisco-data-analytics-essentials"], {"max_weeks": 2}, "too_long"),
        (["cisco-networking-basics"], {}, "irrelevant"),
    ],
)
def test_constraint_violations(catalogue, make_request, courses, constraints, code):
    request = make_request("perform data cleansing", **constraints)
    assert code in codes(validate_roadmap(roadmap(catalogue, request, *courses),
                                          request, catalogue))


def test_completed_course_satisfies_prerequisite_but_cannot_repeat(catalogue, make_request):
    request = make_request("perform data cleansing", completed=["kaggle-python"])
    ok = roadmap(catalogue, request, "kaggle-pandas")
    assert codes(validate_roadmap(ok, request, catalogue)) == set()
    again = roadmap(catalogue, request, "kaggle-python", "kaggle-pandas")
    assert "already_completed" in codes(validate_roadmap(again, request, catalogue))


def test_tampered_facts_are_caught(catalogue, make_request):
    request = make_request("statistics", "business intelligence")
    plan = roadmap(catalogue, request, "cisco-data-analytics-essentials")
    step = plan.steps[0]
    for change, code in [
        ({"hours": 1}, "catalogue_mismatch"),
        ({"end_week": 1}, "weekly_limit"),
        ({"course_id": "made-up"}, "unknown_course"),
        ({"skills_covered": [catalogue.skills.by_label("Haskell")]}, "unsupported_skill"),
    ]:
        bad = plan.model_copy(update={"steps": [step.model_copy(update=change)]})
        assert code in codes(validate_roadmap(bad, request, catalogue)), change


def test_uncovered_gap_is_a_warning_with_options(catalogue, make_request):
    request = make_request("perform data cleansing", "statistics", budget_eur=0)
    plan = roadmap(catalogue, request, "kaggle-python", "kaggle-pandas")
    issues = validate_roadmap(plan, request, catalogue)
    assert codes(issues) == set() and "uncovered_gap" in codes(issues, "warning")
    assert any("cisco-data-analytics-essentials" in i.message for i in issues)


def test_baseline_meets_the_constraints(catalogue, make_request):
    request = make_request("perform data cleansing", "statistics", "data mining", max_weeks=5)
    draft = baseline_draft(request, catalogue)
    plan = assemble_roadmap(draft, request, catalogue, [])
    assert codes(validate_roadmap(plan, request, catalogue)) == set()
