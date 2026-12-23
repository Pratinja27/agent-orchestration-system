from pydantic import BaseModel

from src.schemas import Specialist
from src.tools import ToolRegistry, ToolSpec


class EchoIn(BaseModel):
    text: str


class EchoOut(BaseModel):
    echoed: str


def make_registry(limit=30):
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="echo",
            description="Echo text",
            input_model=EchoIn,
            output_model=EchoOut,
            func=lambda i: {"echoed": i.text},
            allowed_specialists=[Specialist.RESEARCH],
            rate_limit_per_min=limit,
        )
    )
    return reg


def test_successful_call_is_logged():
    reg = make_registry()
    log = reg.call("echo", Specialist.RESEARCH, text="hi")
    assert log.success and log.output == {"echoed": "hi"}
    assert len(reg.logs) == 1


def test_permission_denied():
    log = make_registry().call("echo", Specialist.WRITING, text="hi")
    assert not log.success and "PermissionError" in log.error


def test_invalid_input_rejected():
    log = make_registry().call("echo", Specialist.RESEARCH, wrong=1)
    assert not log.success


def test_unknown_tool():
    log = make_registry().call("nope", Specialist.RESEARCH)
    assert not log.success


def test_rate_limit():
    reg = make_registry(limit=2)
    results = [reg.call("echo", Specialist.RESEARCH, text="x").success for _ in range(3)]
    assert results == [True, True, False]