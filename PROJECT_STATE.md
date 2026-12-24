# PROJECT_STATE

## Project
Project 15: Agent Orchestration System (LangGraph, tools, memory, human-in-the-loop). PDF is the source of truth.

## Environment
- Windows, PowerShell, VS Code
- Python 3.12.10 venv at `.venv` (activate: `.venv\Scripts\Activate.ps1`)
- Repo: https://github.com/Pratinja27/agent-orchestration-system
- Docker, Node, Git installed

## Decisions
- LLM provider: Gemini (Google AI Studio free tier) behind a provider abstraction. OpenAI/Anthropic adapters can be added later.
- Supervisor + reviewer: `gemini-3.5-flash`. Specialists: `gemini-3.5-flash-lite`.
- `gemini-2.5-flash` is blocked for new users (404). Do not use.
- UI: Streamlit.
- Key stored in `.env` (git-ignored). `.env.example` is committed.
## Completed
- Repo, venv, .gitignore, .env.example, Gemini key verified
- `src/llm.py`: LLMClient with role routing, retries, model fallback chain
- `src/schemas.py`: ExecutionPlan with cycle validation
- `src/supervisor.py`: create_plan (task decomposition)
- `src/tools.py` + `src/builtin_tools.py`: registry + 6 tools (file r/w, web search, code exec, db query, api call)
- `src/specialists.py`: tool-calling loop
- `src/reviewer.py`: structured verdicts, fail-safe
- `src/graph.py`: LangGraph (plan, parallel execute, review, synthesize, escalate stub)
- `run_demo.py`: live end-to-end run verified
- 32 tests passing

## Notes
- Free tier often returns 503 on gemini-3.5-flash; fallback chain handles it.

## Next step
Phase 2: memory system. Start with Redis short-term working memory (`src/memory/working.py`).