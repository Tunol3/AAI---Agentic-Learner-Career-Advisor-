"""MCP tools for the microcredential catalogue.

The shared server registers them with:

    from mcp_server.course_tools import register
    register(server)            # server is an mcp.server.MCPServer
"""

import asyncio
from collections.abc import Callable
from typing import Any

from mcp import Client
from mcp.server import MCPServer

from mcp_server.course_service import CourseCatalogue, default_catalogue
from models.schemas import Level

# Calls an MCP tool by name and returns its structured result.
ToolCaller = Callable[[str, dict[str, Any]], dict[str, Any]]


def register(server: MCPServer, catalogue: CourseCatalogue | None = None) -> None:
    def courses() -> CourseCatalogue:
        return catalogue or default_catalogue()

    @server.tool()
    def search_courses(
        skill: str | None = None,
        max_level: Level | None = None,
        budget_eur: float | None = None,
        completed: list[str] | None = None,
        only_ready: bool = False,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search real microcredentials by skill, level, budget and prerequisites.

        skill is an ESCO skill URI or name. budget_eur=0 returns free ones only;
        price_eur null means paid with no verified price. only_ready drops those
        whose prerequisites are not in completed (a list of course ids).
        """
        known = skill is None or courses().skills.resolve(skill) is not None
        found = courses().search(skill, max_level, budget_eur, completed, only_ready, limit)
        fields = {"id", "title", "issuer", "level", "hours", "price_eur", "prerequisites"}
        return {
            "skill_recognised": known,
            "courses": [
                c.model_dump(include=fields) | {"skills": [s.label for s in c.skills]}
                for c in found
            ],
        }

    @server.tool()
    def get_course_details(course_id: str) -> dict[str, Any]:
        """Full catalogue record of one microcredential, including its source URL."""
        course = courses().get(course_id)
        if course is None:
            return {"found": False, "course_id": course_id}
        return {"found": True, "course": course.model_dump()}


def mcp_caller(target: Any) -> ToolCaller:
    """Synchronous caller for anything mcp.Client accepts: a server object,
    StdioServerParameters or a URL. Do not call it from inside an event loop."""

    async def call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        async with Client(target) as client:
            result = await client.call_tool(name, arguments)
        if result.is_error:
            raise RuntimeError(f"MCP tool {name} failed: {result.content}")
        return result.structured_content

    return lambda name, arguments: asyncio.run(call(name, arguments))
