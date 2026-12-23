import json
from types import SimpleNamespace

from src.reviewer import review_output
from src.schemas import Specialist, Subtask

SUBTASK = Subtask(
    id="s1",
    description="summarise",
    specialist=Specialist.WRITING,
    expected_output="one paragraph",
    complexity="low",
)


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)

    def generate(self, prompt, system=None):
        return SimpleNamespace(text=self.responses.pop(0))


def verdict(approved=True, score=8):
    return json.dumps(
        {"score": score, "approved": approved, "feedback": "fb", "issues": []}
    )


def test_approved():
    v = review_output(SUBTASK, "text", llm=FakeLLM([verdict(True, 9)]))
    assert v.approved and v.score == 9


def test_rejected_with_feedback():
    v = review_output(SUBTASK, "text", llm=FakeLLM([verdict(False, 3)]))
    assert not v.approved and v.feedback == "fb"


def test_recovers_from_bad_json():
    v = review_output(SUBTASK, "text", llm=FakeLLM(["garbage", verdict()]))
    assert v.approved


def test_fails_safe_when_reviewer_broken():
    v = review_output(SUBTASK, "text", llm=FakeLLM(["bad", "worse"]))
    assert not v.approved and "reviewer_error" in v.issues