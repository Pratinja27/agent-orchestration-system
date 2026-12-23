from src.graph import build_graph, initial_state
from src.reviewer import ReviewVerdict
from src.schemas import ExecutionPlan
from src.specialists import SpecialistResult


def make_plan(confidence=0.9):
    sub = lambda i, deps: {
        "id": i, "description": f"do {i}", "specialist": "research",
        "expected_output": "text", "complexity": "low", "depends_on": deps,
    }
    return ExecutionPlan(task="t", confidence=confidence, subtasks=[sub("s1", []), sub("s2", ["s1"])])


def fake_specialist(sub, ctx):
    return SpecialistResult(subtask_id=sub.id, answer=f"out-{sub.id}", tool_calls=[], steps=1, completed=True)


def approve(sub, answer, summary=""):
    return ReviewVerdict(score=9, approved=True, feedback="ok")


def reject(sub, answer, summary=""):
    return ReviewVerdict(score=2, approved=False, feedback="bad")


def run(**kw):
    kw.setdefault("planner", lambda t: make_plan())
    kw.setdefault("run_sub", fake_specialist)
    kw.setdefault("reviewer", approve)
    kw.setdefault("synthesizer", lambda t, p, a: "FINAL")
    return build_graph(registry=object(), **kw).invoke(initial_state("t"))


def test_happy_path():
    out = run()
    assert out["final_answer"] == "FINAL" and not out["escalated"]
    assert set(out["approved"]) == {"s1", "s2"}


def test_reject_once_then_approve():
    calls = {"n": 0}

    def flaky(sub, answer, summary=""):
        if sub.id == "s1":
            calls["n"] += 1
            return approve(sub, answer) if calls["n"] > 1 else reject(sub, answer)
        return approve(sub, answer)

    out = run(reviewer=flaky)
    assert out["final_answer"] == "FINAL" and out["attempts"]["s1"] == 1


def test_repeated_rejection_escalates():
    out = run(reviewer=reject)
    assert out["escalated"] and "final_answer" not in out


def test_low_confidence_escalates_before_executing():
    def boom(sub, ctx):
        raise AssertionError("must not run")

    out = run(planner=lambda t: make_plan(0.2), run_sub=boom)
    assert out["escalated"] and out["escalation_reason"] == "low plan confidence"