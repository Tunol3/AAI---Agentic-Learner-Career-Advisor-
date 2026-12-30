# Ionut — Learning guidance and knowledge

![System architecture and responsibilities](../assets/architecture-responsibilities.png)

## Tasks

### Intelligent agents
- [ ] Implement the Learning Planner Agent: create roadmaps from selected careers, skill gaps, learner constraints and progress.
- [ ] Implement the Evaluation Agent: evaluate evidence, relevance and roadmap feasibility; return approval or revision feedback.
- [x] Define system prompts and tool access for both agents.

### Knowledge base and RAG
- [x] Collect and normalize ESCO occupation/skill records and relevant career knowledge.
- [x] Implement data ingestion, document chunking, embeddings and ChromaDB indexing.
- [x] Implement semantic retrieval with source metadata.
- [ ] Expose the retrieval tool to the Career Advisor and Learning Planner.

### Learning tools
- [x] Implement learning schedule calculation.
- [x] Implement roadmap constraint validation.

### MCP — Course catalogue
- [x] Create and maintain the curated course catalogue.
- [x] Implement course retrieval and filtering by skill, level, budget and prerequisites.
- [ ] Expose `search_courses` and `get_course_details` through the shared MCP server.
- [ ] Enable the Learning Planner to invoke course tools through the MCP client.

### User interface (shared)
- [ ] Contribute to the Streamlit interface; individual screens to be assigned later.

### Demonstration
- [ ] Verify RAG retrieval, MCP course lookup, roadmap generation and evaluation.
- [ ] Demonstrate the complete workflow.

## Owned modules

- `agents/learning_planner.py`, `agents/evaluator.py`
- `rag/`, `data/occupations/`, `data/courses/`
- `tools/learning_tools.py`
- `mcp_server/course_tools.py`, `mcp_server/course_service.py`
- Planner and Evaluator prompts

Shared: `models/`, `app.py`, `ui/`

## Setup

Needs Python 3.12. From the repository root:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv -r requirements.txt
.venv\Scripts\python -m agents.demo --offline
```

The first run downloads the embedding model and builds the index in `.chroma/`.
For the real agents, copy `.env.example` to `.env`, put your key in
`GEMINI_API_KEY` and run `python -m agents.demo` without `--offline`. Tests: `python -m pytest`, or
`python -m pytest -m "not embeddings"` for the fast ones.

## Interfaces for integration

| Natalia needs | Use |
| --- | --- |
| Course tools on the MCP server | `mcp_server.course_tools.register(server)`, with `server` an `mcp.server.MCPServer` (MCP SDK 2) |
| Evidence for the Career Advisor | `rag.knowledge.retrieval_tool(kb)` |
| A learner's words as an ESCO skill | `kb.match_skill("data cleaning")`, None when nothing is close |
| Plan or revise | `LearningPlanner(llm, kb, call_course_tool).run(request, previous, feedback)` |
| Check a roadmap or a career recommendation | `EvaluationAgent(llm, kb).evaluate_roadmap(roadmap, request)`, `.evaluate_recommendation(recommendation)` |

`call_course_tool(name, arguments)` returns the tool's structured result. The
shared MCP client can provide it; until then `course_tools.mcp_caller(server)` does.

## To agree with Natalia

- `models/schemas.py` is a proposal. Skills and occupations are identified by ESCO URI everywhere.
- The Career Advisor computes the skill gaps and passes them in `PlanningRequest`; the Planner does not recompute them.
- The catalogue and roadmap contain microcredentials, to match the course topic.
- Added outside the planned structure: `agents/llm.py`, `agents/demo.py`, `rag/skills.py`, `tests/`.

## Log

### 2026-12-30 (with Claude)

- Knowledge base: 12 IT occupations and 338 skills from the ESCO API, 41 microcredentials, 421 indexed chunks.
- Catalogue: provider facts were read from the provider pages. The ESCO skill mapping is ours and needs a human review.
- Planner, Evaluator, tools and MCP course tools written; 50 tests pass. The agent tests use a scripted model.
- Not done: a run with a real language model, registration on the shared MCP server, career guides, user interface.
- Known gap: no free credential covers the essential skills of a user interface designer or an ICT business analyst.
- Model: switched to the Gemini API free tier, `gemini-3.8-flash`. `LLM_PROVIDER` in `.env` still accepts `openai` and `ollama`. The run with the real model waits for a key.
