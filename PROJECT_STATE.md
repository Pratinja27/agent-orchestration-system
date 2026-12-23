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
- `src/llm.py`: LLMClient with role routing + retries
- `src/schemas.py`: ExecutionPlan with cycle validation
- `src/supervisor.py`: create_plan (task decomposition)
- `src/tools.py`: ToolRegistry (permissions, rate limits, call logs)
- `src/builtin_tools.py`: file_read/file_write, web_search, code_exec, db_query, api_call + build_default_registry()
- 20 tests passing

## Next step
Build specialist agents (`src/specialists.py`) that use the registry via a tool-calling loop.