# Natalia — Career discovery and orchestration

![System architecture and responsibilities](../assets/architecture-responsibilities.png)

## Tasks

### Intelligent agents
- [ ] Implement the Learner Profiler Agent: extract and update learner information, ask follow-up questions.
- [ ] Implement the Career Advisor Agent: retrieve career evidence, rank occupations and identify skill gaps.
- [ ] Define system prompts and tool access for both agents.

### Orchestration and shared state
- [ ] Define shared Pydantic models and agent state with Ionut.
- [ ] Implement the LangGraph supervisor and intent-based routing.
- [ ] Implement information exchange between the agents.
- [ ] Implement bounded evaluation and revision loops.
- [ ] Connect all four agents to the orchestration graph.

### Memory
- [ ] Implement short-term conversation checkpoints.
- [ ] Implement SQLite storage for learner profiles, career goals, acquired skills and progress.
- [ ] Retrieve stored context and persist confirmed updates.

### Career tools
- [ ] Implement career compatibility scoring.
- [ ] Implement skill-gap calculation.

### MCP — ESCO
- [ ] Initialize the Career Resources MCP server and register the tools.
- [ ] Implement the shared MCP client.
- [ ] Connect to the ESCO API and expose `search_occupations` and `get_occupation_details`.
- [ ] Enable the Career Advisor to invoke MCP tools and retrieve RAG evidence.

### User interface (shared)
- [ ] Contribute to the Streamlit interface; individual screens to be assigned later.

### Demonstration
- [ ] Verify career discovery, agent routing, MCP occupation lookup and memory across sessions.
- [ ] Demonstrate the complete workflow.

## Owned modules

- `agents/learner_profiler.py`, `agents/career_advisor.py`
- `orchestration/`, `memory/`
- `tools/career_tools.py`
- `mcp_server/server.py`, `mcp_server/client.py`, `mcp_server/esco_tools.py`, `mcp_server/esco_service.py`
- Profiler and Advisor prompts

Shared: `models/`, `app.py`, `ui/`
