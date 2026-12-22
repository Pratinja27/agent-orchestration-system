import pytest
from pydantic import ValidationError

from src.schemas import ExecutionPlan


def make_subtask(id, deps=None):
    return {
        "id": id,
        "description": f"do {id}",
        "specialist": "research",
        "expected_output": "text",
        "complexity": "low",
        "depends_on": deps or [],
    }


def test_valid_plan():
    plan = ExecutionPlan(
        task="t",
        confidence=0.9,
        subtasks=[make_subtask("a"), make_subtask("b", ["a"])],
    )
    assert len(plan.subtasks) == 2


def test_cycle_rejected():
    with pytest.raises(ValidationError):
        ExecutionPlan(
            task="t",
            confidence=0.9,
            subtasks=[make_subtask("a", ["b"]), make_subtask("b", ["a"])],
        )


def test_unknown_dependency_rejected():
    with pytest.raises(ValidationError):
        ExecutionPlan(task="t", confidence=0.9, subtasks=[make_subtask("a", ["zzz"])])