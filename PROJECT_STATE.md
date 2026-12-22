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
- Repo cloned, venv created, .gitignore, .env.example
- Core deps installed: langgraph, langchain-google-genai, google-genai, pydantic, python-dotenv
- Gemini connection verified for both models

## Next step
Phase 1: build the LLM provider abstraction (`src/llm.py`) with retries for free-tier 429 errors.