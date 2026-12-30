"""Catalogue data, search and the MCP tools."""

import pytest
from mcp.server import MCPServer

from mcp_server.course_service import CourseCatalogue
from mcp_server.course_tools import mcp_caller, register


def ids(courses):
    return [c.id for c in courses]


def test_every_entry_has_a_source_and_skills(catalogue):
    assert len(catalogue.courses) >= 15
    for c in catalogue.courses.values():
        assert c.url.startswith("https://") and c.hours_basis and c.checked
        assert c.skills and c.provider_skills


def test_search_by_skill_name_level_and_budget(catalogue):
    free = catalogue.search("Python", max_level="beginner", budget_eur=0, limit=50)
    assert "kaggle-python" in ids(free)
    assert all(c.price_eur == 0 and c.level == "beginner" for c in free)
    assert all("Python (computer programming)" in [s.label for s in c.skills] for c in free)
    paid = catalogue.search("Python", max_level="beginner", budget_eur=100, limit=50)
    assert "ibm-data-analyst" in ids(paid) and "ibm-data-analyst" not in ids(free)


def test_search_respects_prerequisites_and_completed(catalogue):
    assert "cisco-python-essentials-2" in ids(catalogue.search("Python", limit=50))
    ready = catalogue.search("Python", only_ready=True, limit=50)
    assert "cisco-python-essentials-2" not in ids(ready)
    done = ["cisco-python-essentials-1"]
    ready = catalogue.search("Python", completed=done, only_ready=True, limit=50)
    assert "cisco-python-essentials-2" in ids(ready)
    assert "cisco-python-essentials-1" not in ids(ready)


def test_unknown_skill_matches_nothing(catalogue):
    assert catalogue.search("underwater basket weaving") == []


def test_catalogue_rejects_unknown_prerequisites(catalogue):
    course = catalogue.get("kaggle-pandas")
    with pytest.raises(ValueError, match="unknown prerequisites"):
        CourseCatalogue([course], catalogue.skills)


def test_tools_work_through_an_mcp_client():
    server = MCPServer("test")
    register(server)
    call = mcp_caller(server)
    found = call("search_courses", {"skill": "Python", "budget_eur": 0, "limit": 2})
    assert found["skill_recognised"] and len(found["courses"]) == 2
    details = call("get_course_details", {"course_id": found["courses"][0]["id"]})
    assert details["found"] and details["course"]["url"].startswith("https://")
    assert call("get_course_details", {"course_id": "nope"}) == {
        "found": False, "course_id": "nope"}
    assert call("search_courses", {"skill": "no such skill"}) == {
        "skill_recognised": False, "courses": []}
    with pytest.raises(RuntimeError):
        call("search_courses", {"max_level": "wizard"})
