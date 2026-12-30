"""Download the ESCO occupations and skills used by the project.

Run from the repository root:  python -m rag.fetch_esco

Writes data/occupations/occupations.json and data/occupations/skills.json. Both
use ESCO URIs as identifiers, the same ones the ESCO API returns, so records can
be joined with the results of the ESCO MCP tools.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import httpx

API = "https://ec.europa.eu/esco/api/resource/"
OUT = Path(__file__).resolve().parents[1] / "data" / "occupations"
OCCUPATION_URI = "http://data.europa.eu/esco/occupation/"

# IT occupations covered by the first version of the knowledge base.
OCCUPATIONS = {
    "data analyst": "d3edb8f8-3a06-47a0-8fb9-9b212c006aa2",
    "data scientist": "258e46f9-0075-4a2e-adae-1ff0477e0f30",
    "database administrator": "8c57af09-719c-42b3-be40-6ed4946236cc",
    "database developer": "b11e1742-5e28-4270-b081-b0193d85ee7d",
    "software developer": "f2b15a0e-e65a-438a-affb-29b9d50b77d1",
    "web developer": "c40a2919-48a9-40ea-b506-1f34f693496d",
    "user interface developer": "866c7813-2c03-47d7-9bdc-192cfbace57c",
    "user interface designer": "96e20037-0a25-4bf6-a25e-808d1605d890",
    "ICT security administrator": "0464b062-cea6-4164-b10d-956c61956ae7",
    "ICT network administrator": "81480b40-a318-47f3-9b2c-56b69ed67d95",
    "ICT system administrator": "9e2e6e1e-363b-4e1b-a673-7bc0f7343300",
    "ICT business analyst": "fe0fa514-b48d-4a53-9757-a283c0baacf0",
}


def fetch(client: httpx.Client, kind: str, uri: str) -> dict:
    for attempt in range(3):
        try:
            response = client.get(API + kind, params={"uri": uri, "language": "en"})
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError:
            if attempt == 2:
                raise
    raise AssertionError("unreachable")


def english(record: dict) -> dict:
    """Keep the English fields of an ESCO record."""
    description = record.get("description", {}).get("en", {})
    return {
        "uri": record["uri"],
        "label": record["title"],
        "alt_labels": record.get("alternativeLabel", {}).get("en", []),
        "description": description.get("literal", "").replace("\xa0", " ").strip(),
    }


def occupation_record(record: dict) -> dict:
    links = record["_links"]
    return english(record) | {
        "code": record.get("code"),
        "essential_skills": [s["uri"] for s in links.get("hasEssentialSkill", [])],
        "optional_skills": [s["uri"] for s in links.get("hasOptionalSkill", [])],
    }


def skill_record(record: dict) -> dict:
    links = record["_links"].get("hasSkillType", [])
    links = links if isinstance(links, list) else [links]
    skill_type = "knowledge" if any(s["uri"].endswith("knowledge") for s in links) else "skill"
    return english(record) | {"type": skill_type}


def write(name: str, records: list[dict]) -> None:
    payload = {
        "source": "ESCO, European Commission (https://esco.ec.europa.eu)",
        "api": API,
        "retrieved": date.today().isoformat(),
        "records": sorted(records, key=lambda r: r["label"].lower()),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{path}: {len(records)} records")


def main() -> None:
    with httpx.Client(timeout=60) as client, ThreadPoolExecutor(8) as pool:
        uris = [OCCUPATION_URI + uuid for uuid in OCCUPATIONS.values()]
        occupations = [
            occupation_record(r) for r in pool.map(lambda u: fetch(client, "occupation", u), uris)
        ]
        skill_uris = sorted(
            {u for o in occupations for u in o["essential_skills"] + o["optional_skills"]}
        )
        skills = [skill_record(r) for r in pool.map(lambda u: fetch(client, "skill", u), skill_uris)]
    write("occupations.json", occupations)
    write("skills.json", skills)


if __name__ == "__main__":
    main()
