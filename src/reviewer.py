import json

from pydantic import BaseModel, Field, ValidationError

from src.llm import LLMClient
from src.schemas import Subtask
from src.supervisor import _strip_fences

SYSTEM_PROMPT = """You are a strict reviewer agent. You validate a specialist's output
against the subtask it was given. Return ONLY valid JSON (no markdown fences):
{
  "score": <integer 1-10 overall quality>,
  "approved": <true or false>,
  "feedback": "<specific, actionable feedback; what is wrong or missing>",
  "issues": ["<short issue>", ...]
}
Approve only if the output fully addresses the subtask, matches the expected format,
and is supported by the tool results shown. Be specific when rejecting."""


class ReviewVerdict(BaseModel):
    score: int = Field(ge=1, le=10)
    approved: bool
    feedback: str
    issues: list[str] = Field(default_factory=list)


def review_output(
    subtask: Subtask,
    answer: str,
    tool_summary: str = "",
    llm=None,
    max_attempts: int = 2,
) -> ReviewVerdict:
    llm = llm or LLMClient("reviewer")
    prompt = (
        f"Subtask: {subtask.description}\n"
        f"Expected output: {subtask.expected_output}\n"
        f"Specialist type: {subtask.specialist.value}\n\n"
        f"Specialist's tool activity:\n{tool_summary or '(none)'}\n\n"
        f"Specialist's output:\n{answer}"
    )
    last_error = ""
    for _ in range(max_attempts):
        full = prompt
        if last_error:
            full += f"\n\nYour previous reply was invalid: {last_error}\nReturn valid JSON only."
        resp = llm.generate(full, system=SYSTEM_PROMPT)
        try:
            return ReviewVerdict(**json.loads(_strip_fences(resp.text)))
        except (json.JSONDecodeError, ValidationError, TypeError) as e:
            last_error = str(e)
    # Fail safe: if the reviewer cannot produce a verdict, do not silently approve.
    return ReviewVerdict(
        score=1,
        approved=False,
        feedback=f"Reviewer failed to produce a valid verdict: {last_error}",
        issues=["reviewer_error"],
    )