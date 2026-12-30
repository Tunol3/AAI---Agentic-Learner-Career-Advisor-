"""Match free-text skill names ("Python", "SQL") to ESCO skills."""

import json
import re
from functools import lru_cache
from pathlib import Path

from models.schemas import EscoRef

SKILLS_FILE = Path(__file__).resolve().parents[1] / "data" / "occupations" / "skills.json"


def normalise(name: str) -> str:
    """Lower-case and drop ESCO qualifiers: "Python (computer programming)" -> "python"."""
    name = re.sub(r"\s*\([^)]*\)", "", name.lower())
    return re.sub(r"\s+", " ", name).strip()


class SkillIndex:
    def __init__(self, records: list[dict]):
        self.records = {r["uri"]: r for r in records}
        self._labels = {r["label"]: self._ref(r) for r in records}
        self._names: dict[str, EscoRef] = {}
        # Preferred labels win over alternative labels of other skills.
        for r in records:
            self._names.setdefault(normalise(r["label"]), self._ref(r))
        for r in records:
            for alt in r["alt_labels"]:
                self._names.setdefault(normalise(alt), self._ref(r))

    @staticmethod
    def _ref(record: dict) -> EscoRef:
        return EscoRef(uri=record["uri"], label=record["label"])

    def by_label(self, label: str) -> EscoRef | None:
        """Exact preferred label."""
        return self._labels.get(label)

    def resolve(self, name: str) -> EscoRef | None:
        """URI, preferred label or alternative label. None when nothing matches."""
        if name in self.records:
            return self._ref(self.records[name])
        return self._names.get(normalise(name))


@lru_cache(maxsize=1)
def default_skill_index() -> SkillIndex:
    return SkillIndex(json.loads(SKILLS_FILE.read_text(encoding="utf-8"))["records"])
