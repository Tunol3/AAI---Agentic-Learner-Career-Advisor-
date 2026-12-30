# Learner Career Advisor

A multi-agent advisor that turns a learner's background and career goal into a short, ordered path of real microcredentials, with a reason for each one.

Workload and logs: [Person 1](planning/person-1.md) · [Person 2](planning/person-2.md)

## What we want to achieve

- Understand a learner's skills, goals, weekly hours and budget through a short chat.
- Rank the target jobs by how well the learner's skills cover them, and show the gaps.
- Recommend 3 to 5 microcredentials, in order, that close the most important gaps.
- Remember the learner between sessions, and update the path when they finish a course.
- Show that the agents help, by comparing them with a single model prompt.

**Example:** a computer science student knows Python and SQL, has 8 hours a week and wants to work with data. The advisor ranks the jobs, the student picks data analyst and gets a path. Weeks later they report a finished course, and the path changes.

## Scope

| In | Out |
| --- | --- |
| Three jobs: data analyst, data engineer, machine learning engineer (to be checked against ESCO) | Careers outside IT |
| 40 to 60 hand-collected microcredentials | Matching to job vacancies |
| Skill gaps, job ranking and learning paths | Enrolment and issuing credentials |
| Learner memory and progress updates | Optional extras such as Docker deployment |

If time runs short, we keep one job with a full catalogue instead of three.

## Architecture

```mermaid
flowchart TD
    UI["Learner, on a Streamlit page"] <--> S["LangGraph supervisor<br/>routing, shared state, up to 3 revisions"]
    S <--> P["Learner profiler"]
    S <--> A["Career advisor"]
    S <--> L["Learning planner"]
    S <--> E["Evaluator"]
    P <--> M[("SQLite memory")]
    A <--> K["MCP server: ESCO records, course catalogue"]
    L <--> K
    A <--> R[("RAG in ChromaDB: guides, course descriptions")]
    L <--> R
    E <--> C["Code checks: course exists, order, hours, budget"]
```

| Part | What it does | Owner |
| --- | --- | --- |
| Supervisor | Reads the request, routes it, keeps shared state and limits revisions | Person 1 |
| Learner profiler | Builds the profile and records finished courses, both confirmed by the learner | Person 1 |
| Career advisor | Ranks the jobs and explains the gaps with sources | Person 2 |
| Learning planner | Picks and orders microcredentials | Person 2 |
| Evaluator | Approves a result or returns specific objections | Person 1 |
| Memory | Checkpoints hold the conversation; SQLite holds the profile, goals and progress | Person 1 |
| MCP server | `search_occupations`, `get_occupation_details`, `search_courses` | Person 2 |
| RAG | Finds passages in career guides and course descriptions | Person 2 |
| Local tools | `match_learner_skills`, `calculate_skill_gap`, `update_learning_progress` | Person 2 |
| Interface | Chat, job ranking, learning path, agent activity | Person 2 |

### How requests are routed

| Request | Route |
| --- | --- |
| Find careers | Profiler, advisor, evaluator |
| Become a data analyst | Profiler, advisor, planner, evaluator |
| Compare careers | Advisor, evaluator |
| Report a finished course | Profiler, memory update, planner, evaluator |
| Change the path | Memory lookup, planner, evaluator |

### Rules the design follows

- Code calculates scores and checks facts. The model explains them.
- The match score is the weights of the skills the learner has, divided by the weights of all core skills for the job, times 100.
- Exact facts come from the MCP server. RAG supplies explanations and sources.
- Every recommended course must be in the catalogue. If no course closes a gap, the advisor says so.
- After three failed revisions, the learner sees the best draft with its open objections.

### Technology

Python, LangGraph, Pydantic, MCP Python SDK, ChromaDB, Sentence Transformers, SQLite, Streamlit and Pytest.

- Keep `mcp` below version 2. `langchain-mcp-adapters` 0.3.2 does not accept version 2.
- The model is not decided: Gemini API, OpenAI API or local Ollama. Call it through one function so it can be swapped.
- Keep API keys in a `.env` file that Git ignores, and test with invented learners only.

## Data contracts (draft, to agree in week 1)

Both halves depend on these four, so change them only when both people agree.

| Contract | Fields |
| --- | --- |
| Learner profile | id, education, skills, interests, goal, weekly hours, budget, language, finished courses |
| Course record | id, title, awarding body, country, link, learning outcomes, ESCO skills, workload, level, assessment type, quality assurance, prerequisites, stackability, cost, language, date checked |
| Learning path | learner id, job, ordered courses with the gap and reason for each, total hours, total cost, uncovered gaps |
| Evaluator feedback | approved or not, objections, agent to revise, revision number |

## Schedule

Six weeks, to be fitted to the real deadline.

| Week | Result |
| --- | --- |
| 1 | Topic registered, contracts agreed, ESCO prepared, 15 data analyst courses |
| 2 | Supervisor with placeholder agents, code checks, MCP server, functional tools |
| 3 | Planner, advisor and evaluator working: first complete run on a bare page |
| 4 | Profiler, stored memory and RAG |
| 5 | Full interface, courses for the other two jobs, sample learners |
| 6 | Testing, comparisons, documentation and presentation |

## Shared work

- [ ] Register the topic and presentation slot (week 1, before any implementation)
- [ ] Agree on architecture and data contracts (week 1)
- [ ] Integrate all four agents (weeks 3 to 5)
- [ ] Perform end-to-end testing (week 6)
- [ ] Write project documentation (week 6)
- [ ] Prepare final presentation and demonstration (week 6)

## Open questions

- [ ] When is the deadline?
- [ ] Does the course require memory, MCP and RAG?
- [ ] Which model will the app call, and who pays for it?
- [ ] Does ESCO contain all three jobs, and does it mark which skills are essential?
- [ ] Do both people agree to the changes made to the original plan: microcredential paths, a match score based only on skill coverage, a progress update tool, an evaluator on every route, and the MCP server in week 2?
