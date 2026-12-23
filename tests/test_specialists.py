import json
from types import SimpleNamespace

from pydantic import BaseModel

from src.schemas import Specialist, Subtask
from src.specialists import run_specialist
from src.tools import ToolRegistry, ToolSpec


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate(self, prompt, system=None):
        return SimpleNamespace(text=self.responses.pop(0))


class In(BaseModel):
    text: str


class Out(BaseModel):
    echoed: str


def make_registry():
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="echo",
            description="Echo text",
            input_model=In,
            output_model=Out,
            func=lambda i: {"echoed": i.text},
            allowed_specialists=[Specialist.RESEARCH],
        )
    )
    return reg


SUBTASK = Subtask(
    id="s1",
    description="echo hello",
    specialist=Specialist.RESEARCH,
    expected_output="text",
    complexity="low",
)


def tool_msg(text="hello"):
    return json.dumps({"action": "tool", "tool": "echo", "args": {"text": text}})


def final_msg(answer="done"):
    return json.dumps({"action": "final", "answer": answer})


def test_tool_then_final():
    res = run_specialist(SUBTASK, {}, make_registry(), FakeLLM([tool_msg(), final_msg("ok")]))
    assert res.completed and res.answer == "ok"
    assert len(res.tool_calls) == 1 and res.tool_calls[0].success


def test_recovers_from_invalid_json():
    res = run_specialist(SUBTASK, {}, make_registry(), FakeLLM(["not json", final_msg()]))
    assert res.completed and res.steps == 2


def test_unknown_tool_is_logged_and_loop_continues():
    bad = json.dumps({"action": "tool", "tool": "nope", "args": {}})
    res = run_specialist(SUBTASK, {}, make_registry(), FakeLLM([bad, final_msg()]))
    assert res.completed and not res.tool_calls[0].success


def test_max_steps_marks_incomplete():
    res = run_specialist(
        SUBTASK, {}, make_registry(), FakeLLM([tool_msg(), tool_msg()]), max_steps=2
    )
    assert not res.completed and len(res.tool_calls) == 2