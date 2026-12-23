import json

from pydantic import BaseModel

from src.llm import LLMClient
from src.schemas import Subtask
from src.supervisor import _strip_fences
from src.tools import ToolCallLog, ToolRegistry

ROLE_HINTS = {
    "research": "You are a research specialist. Find and verify information using your tools.",
    "data_analysis": "You are a data analysis specialist. Query and analyse data accurately.",
    "writing": "You are a writing specialist. Produce clear, well-structured text from the given inputs.",
    "code_execution": "You are a code specialist. Write and run Python to solve the subtask.",
}


class SpecialistResult(BaseModel):
    subtask_id: str
    answer: str
    tool_calls: list[ToolCallLog]
    steps: int
    completed: bool


def _system_prompt(subtask: Subtask, registry: ToolRegistry) -> str:
    tools = registry.tools_for(subtask.specialist)
    tool_lines = "\n".join(
        f"- {t.name}: {t.description}. Args schema: "
        f"{json.dumps(t.input_model.model_json_schema().get('properties', {}))}"
        for t in tools
    ) or "(no tools available)"
    return f"""{ROLE_HINTS[subtask.specialist.value]}
Available tools:
{tool_lines}

Respond with ONLY one JSON object per turn (no markdown fences):
To call a tool: {{"action": "tool", "tool": "<name>", "args": {{...}}}}
To finish:      {{"action": "final", "answer": "<your complete result>"}}
Only use the tools listed. Base answers on tool results, do not invent facts."""


def run_specialist(
    subtask: Subtask,
    context: dict[str, str],
    registry: ToolRegistry,
    llm=None,
    max_steps: int = 6,
) -> SpecialistResult:
    llm = llm or LLMClient("specialist")
    system = _system_prompt(subtask, registry)
    ctx = "\n".join(f"[{k}] {v}" for k, v in context.items()) or "(none)"
    transcript = (
        f"Subtask: {subtask.description}\n"
        f"Expected output: {subtask.expected_output}\n"
        f"Required inputs: {subtask.required_inputs}\n"
        f"Outputs from earlier subtasks:\n{ctx}\n"
    )
    calls: list[ToolCallLog] = []
    last_text = ""

    for step in range(1, max_steps + 1):
        resp = llm.generate(transcript, system=system)
        last_text = resp.text
        try:
            msg = json.loads(_strip_fences(resp.text))
            action = msg["action"]
        except (json.JSONDecodeError, KeyError, TypeError):
            transcript += "\nSystem: your last reply was not valid JSON in the required format. Try again.\n"
            continue

        if action == "final":
            return SpecialistResult(
                subtask_id=subtask.id,
                answer=str(msg.get("answer", "")),
                tool_calls=calls,
                steps=step,
                completed=True,
            )

        if action == "tool":
            args = msg.get("args") if isinstance(msg.get("args"), dict) else {}
            log = registry.call(str(msg.get("tool", "")), subtask.specialist, **args)
            calls.append(log)
            observation = json.dumps(log.output) if log.success else f"ERROR: {log.error}"
            transcript += (
                f"\nAssistant called {log.tool} with {json.dumps(args)}\n"
                f"Tool result: {observation[:3000]}\n"
            )
        else:
            transcript += "\nSystem: action must be 'tool' or 'final'.\n"

    return SpecialistResult(
        subtask_id=subtask.id,
        answer=last_text,
        tool_calls=calls,
        steps=max_steps,
        completed=False,
    )