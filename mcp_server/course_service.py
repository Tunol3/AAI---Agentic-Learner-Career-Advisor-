"""Microcredential catalogue: loading, search and details. No MCP code here."""

import json
from functools import lru_cache
from pathlib import Path

from models.schemas import LEVELS, EscoRef, Level, Microcredential
from rag.skills import SkillIndex, default_skill_index

CATALOGUE = Path(__file__).resolve().parents[1] / "data" / "courses" / "catalogue.json"


class CourseCatalogue:
    def __init__(self, courses: list[Microcredential], skills: SkillIndex):
        self.skills = skills
        self.courses = {c.id: c for c in courses}
        if len(self.courses) != len(courses):
            raise ValueError("Duplicate course ids in the catalogue")
        for course in courses:
            unknown = set(course.prerequisites) - self.courses.keys()
            if unknown:
                raise ValueError(f"{course.id}: unknown prerequisites {sorted(unknown)}")

    @classmethod
    def load(cls, path: Path = CATALOGUE, skills: SkillIndex | None = None) -> "CourseCatalogue":
        """Read the catalogue, turning ESCO skill labels into full references."""
        skills = skills or default_skill_index()
        courses = []
        for raw in json.loads(path.read_text(encoding="utf-8"))["courses"]:
            refs = []
            for label in raw.pop("esco_skills"):
                ref = skills.by_label(label)
                if ref is None:
                    raise ValueError(f"{raw['id']}: {label!r} is not an ESCO skill label")
                refs.append(ref)
            courses.append(Microcredential(**raw, skills=refs))
        return cls(courses, skills)

    def get(self, course_id: str) -> Microcredential | None:
        return self.courses.get(course_id)

    def search(
        self,
        skill: str | None = None,
        max_level: Level | None = None,
        budget_eur: float | None = None,
        completed: list[str] | None = None,
        only_ready: bool = False,
        limit: int = 10,
    ) -> list[Microcredential]:
        """Filter the catalogue. Free and short credentials come first.

        skill: ESCO URI or a name such as "Python". Unknown names match nothing.
        budget_eur: 0 keeps free credentials only. A positive budget also keeps
            credentials whose price is not verified (price_eur is null).
        only_ready: drop credentials with prerequisites missing from `completed`.
        """
        done = set(completed or [])
        ref: EscoRef | None = None
        if skill:
            ref = self.skills.resolve(skill)
            if ref is None:
                return []

        def keep(course: Microcredential) -> bool:
            if course.id in done:
                return False
            if ref and ref.uri not in {s.uri for s in course.skills}:
                return False
            if max_level and LEVELS.index(course.level) > LEVELS.index(max_level):
                return False
            if budget_eur is not None and not affordable(course, budget_eur):
                return False
            return not (only_ready and set(course.prerequisites) - done)

        found = [c for c in self.courses.values() if keep(c)]
        found.sort(key=lambda c: (c.price_eur != 0, LEVELS.index(c.level), c.hours, c.id))
        return found[:limit]


def affordable(course: Microcredential, budget_eur: float) -> bool:
    if course.price_eur is None:
        return budget_eur > 0
    return course.price_eur <= budget_eur


@lru_cache(maxsize=1)
def default_catalogue() -> CourseCatalogue:
    return CourseCatalogue.load()
