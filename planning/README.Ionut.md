# Ionut — Learning guidance and knowledge

![System architecture and responsibilities](../assets/architecture-responsibilities.png)

## Tasks

### Intelligent agents
- [ ] Implement the Learning Planner Agent: create roadmaps from selected careers, skill gaps, learner constraints and progress.
- [ ] Implement the Evaluation Agent: evaluate evidence, relevance and roadmap feasibility; return approval or revision feedback.
- [ ] Define system prompts and tool access for both agents.

### Knowledge base and RAG
- [ ] Collect and normalize ESCO occupation/skill records and relevant career knowledge.
- [ ] Implement data ingestion, document chunking, embeddings and ChromaDB indexing.
- [ ] Implement semantic retrieval with source metadata.
- [ ] Expose the retrieval tool to the Career Advisor and Learning Planner.

### Learning tools
- [ ] Implement learning schedule calculation.
- [ ] Implement roadmap constraint validation.

### MCP — Course catalogue
- [ ] Create and maintain the curated course catalogue.
- [ ] Implement course retrieval and filtering by skill, level, budget and prerequisites.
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
