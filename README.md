# CareerPath AI — Learner Career Advisor

CareerPath AI is a multi-agent AI system that helps learners identify suitable careers and develop the skills needed to pursue them. It combines personalized career recommendations, skill-gap analysis and adaptive learning roadmaps.

## Problem

Learners often struggle to connect their current skills and interests with suitable career opportunities. Career information is fragmented, learning resources are difficult to evaluate, and generic recommendations rarely account for individual goals, available study time or progress.

CareerPath AI addresses these problems by combining a persistent learner profile with occupational data, specialized AI agents and evidence-based recommendations.

## Scope

- Build a learner profile from education, skills, interests, experience, goals and learning constraints.
- Recommend and compare occupations using career knowledge and transparent compatibility scores.
- Identify missing skills for a selected career.
- Generate learning roadmaps with courses, practical projects, prerequisites and milestones.
- Track confirmed learning progress and adapt recommendations across sessions.
- Evaluate recommendations for relevance, feasibility and consistency with retrieved evidence.

The system supports career exploration and learning decisions. It does not predict employment outcomes or guarantee job placement.

## Architecture

Four specialized LLM agents operate under a LangGraph supervisor. They exchange structured information through shared state and access memory, retrieval and external services as needed.

![CareerPath AI system architecture](assets/system-architecture.png)

### Agents

| Agent | Responsibility |
| --- | --- |
| Learner Profiler | Collects and updates learner information. Identifies missing details and retrieves previous progress. |
| Career Advisor | Retrieves occupational knowledge, compares career requirements against the learner profile and recommends suitable careers. |
| Learning Planner | Converts skill gaps into a personalized roadmap with resources, prerequisites and milestones. |
| Evaluation Agent | Checks recommendations and roadmaps against evidence, learner constraints and learning objectives. Requests revisions when necessary. |

### Orchestration

The LangGraph supervisor routes requests according to intent and available context. Agents exchange validated profiles, recommendations, skill gaps, roadmaps and evaluation results through shared state.

The evaluator can trigger targeted revisions. A bounded revision loop prevents repeated execution when issues remain unresolved.

### Memory

- **Short-term memory:** conversation history and graph state, maintained through LangGraph checkpoints.
- **Long-term memory:** learner profiles, career goals, acquired skills and learning progress, stored in SQLite.

Memory influences subsequent agent behavior. For example, completing a course updates the learner's profile and changes future roadmap recommendations.

### Retrieval-Augmented Generation (RAG)

The knowledge base contains ESCO occupational and skill records, curated career guides and learning resources. Documents are normalized, embedded and indexed in ChromaDB with source metadata.

The Career Advisor and Learning Planner retrieve relevant information before generating recommendations. Responses reference retrieved evidence rather than relying solely on the LLM's built-in knowledge.

### Tools and MCP

| Tool | Purpose |
| --- | --- |
| Career knowledge retrieval | Finds relevant occupational evidence and source references. |
| Skill-gap calculation | Compares current skills with occupation requirements. |
| Career compatibility scoring | Calculates a reproducible match score using skills, interests and preferences. |
| Course search | Finds resources appropriate for a skill, level and budget. |
| Learning schedule calculation | Distributes learning activities within the learner’s available study time. |
| Roadmap constraint validation | Checks weekly study limits and prerequisite order. |

A single **Career Resources MCP server** exposes two tool modules: occupation search and details through the ESCO API, and course search and details through a curated course catalogue. Agents discover and invoke these tools through a shared MCP client.

## Application workflow

1. The learner provides information or resumes an existing profile.
2. The supervisor routes the request to the relevant agents.
3. The Career Advisor retrieves career evidence, calls tools and returns ranked recommendations.
4. The learner selects a target career.
5. The Learning Planner identifies skill gaps and generates a roadmap.
6. The Evaluation Agent validates the result; the supervisor requests revisions if required.
7. Confirmed progress is saved and used to adapt future recommendations.

## Technology stack

| Component | Technology |
| --- | --- |
| Programming language | Python |
| LLM | Google Gemini API (free tier); OpenAI or a local Ollama model also supported |
| Agent orchestration | LangGraph |
| LLM and tool integration | LangChain |
| Data validation | Pydantic |
| Persistent memory | SQLite |
| Vector database | ChromaDB |
| Embeddings | Sentence Transformers |
| MCP | Official MCP Python SDK |
| Career data | European Commission ESCO |
| User interface | Streamlit |

## Repository structure

```text
careerpath-ai/
├── app.py                  # Streamlit entry point
├── agents/                 # Profiler, Advisor, Planner, Evaluator
├── orchestration/          # Supervisor, graph and shared state
├── memory/                 # Learner profiles and checkpoints
├── models/                 # Shared Pydantic schemas
├── prompts/                # Agent system prompts
├── tools/                  # Career scoring, skill gaps and learning tools
├── mcp_server/             # MCP server, client, ESCO and course modules
├── rag/                    # Data ingestion, embeddings and retrieval
├── data/                   # Career records and course catalogue
├── ui/                     # Chat, career dashboard and roadmap
├── assets/                 # Architecture diagram
├── requirements.txt
├── .env.example
└── README.md
```

The structure and technology stack describe the intended implementation; the application is not yet implemented.

## Data sources and documentation

- [ESCO classification](https://esco.ec.europa.eu/en/use-esco/download)
- [ESCO Web Services API](https://esco.ec.europa.eu/en/use-esco/use-esco-services-api/esco-web-service-api)
- [LangGraph documentation](https://docs.langchain.com/oss/python/langgraph/overview)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
