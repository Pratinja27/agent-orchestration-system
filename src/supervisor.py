import json

from pydantic import ValidationError

from src.llm import LLMClient
from src.schemas import ExecutionPlan

SYSTEM_PROMPT = """You are a supervisor agent that decomposes complex tasks into subtasks.
Return ONLY valid JSON (no markdown fences) matching this shape:
{
  "task": "<original task>",
  "confidence": <float 0.0-1.0, how confident you are in this plan>,
  "subtasks": [
    {
      "id": "s1",
      "description": "<what to do>",
      "specialist": "research" | "data_analysis" | "writing" | "code_execution",
      "required_inputs": ["<inputs needed>"],
      "expected_output": "<format of the result>",
      "complexity": "low" | "medium" | "high",
      "depends_on": ["<ids of subtasks whose output this needs>"]
    }
  ]
}
Rules: ids are unique (s1, s2, ...). Use depends_on only for real data dependencies so
independent subtasks can run in parallel. No cycles. Keep plans between 2 and 6 subtasks."""


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    return text.strip()


def create_plan(task: str, memory_context: str = "", max_attempts: int = 2) -> ExecutionPlan:
    client = LLMClient("supervisor")
    prompt = f"Task: {task}"
    if memory_context:
        prompt += f"\n\nRelevant past knowledge:\n{memory_context}"

    last_error = ""
    for _ in range(max_attempts):
        full_prompt = prompt
        if last_error:
            full_prompt += f"\n\nYour previous answer was invalid: {last_error}\nFix it and return valid JSON only."
        resp = client.generate(full_prompt, system=SYSTEM_PROMPT)
        try:
            data = json.loads(_strip_fences(resp.text))
            return ExecutionPlan(**data)
        except (json.JSONDecodeError, ValidationError, TypeError) as e:
            last_error = str(e)
    raise ValueError(f"Supervisor failed to produce a valid plan: {last_error}")