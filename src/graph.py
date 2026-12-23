from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from src.builtin_tools import build_default_registry
from src.llm import LLMClient
from src.reviewer import ReviewVerdict, review_output
from src.specialists import SpecialistResult, run_specialist
from src.supervisor import create_plan


class AgentState(TypedDict, total=False):
    task: str
    plan: Any
    approved: dict
    candidates: dict
    feedback: dict
    attempts: dict
    final_answer: str
    escalated: bool
    escalation_reason: str
    events: list


def initial_state(task: str) -> AgentState:
    return {
        "task": task,
        "approved": {},
        "candidates": {},
        "feedback": {},
        "attempts": {},
        "escalated": False,
        "events": [],
    }


def _default_synth(task, plan, approved) -> str:
    parts = "\n\n".join(f"[{s.id}] {s.description}\n{approved[s.id]}" for s in plan.subtasks)
    prompt = (
        f"Original task: {task}\n\nCompleted subtask results:\n{parts}\n\n"
        "Combine these into one coherent final deliverable that fully answers the task."
    )
    return LLMClient("supervisor").generate(prompt).text


def build_graph(
    planner=None,
    run_sub=None,
    reviewer=None,
    synthesizer=None,
    registry=None,
    max_attempts: int = 2,
    min_confidence: float = 0.5,
    max_workers: int = 3,
):
    registry = registry or build_default_registry()
    planner = planner or create_plan
    run_sub = run_sub or (lambda sub, ctx: run_specialist(sub, ctx, registry))
    reviewer = reviewer or review_output
    synthesizer = synthesizer or _default_synth

    def plan_node(state):
        plan = planner(state["task"])
        return {
            "plan": plan,
            "events": state["events"] + [f"planned {len(plan.subtasks)} subtasks (confidence {plan.confidence})"],
        }

    def after_plan(state):
        return "escalate" if state["plan"].confidence < min_confidence else "execute"

    def execute_node(state):
        plan, approved, feedback = state["plan"], state["approved"], state["feedback"]
        ready = [
            s for s in plan.subtasks
            if s.id not in approved and all(d in approved for d in s.depends_on)
        ]

        def work(sub):
            ctx = {d: approved[d] for d in sub.depends_on}
            if feedback.get(sub.id):
                ctx["reviewer_feedback"] = feedback[sub.id]
            res: SpecialistResult = run_sub(sub, ctx)
            summary = "\n".join(
                f"{c.tool}: {'ok' if c.success else 'ERROR ' + str(c.error)}" for c in res.tool_calls
            )
            return sub.id, {"answer": res.answer, "summary": summary, "completed": res.completed}

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            candidates = dict(pool.map(work, ready))
        return {
            "candidates": candidates,
            "events": state["events"] + [f"executed {sorted(candidates)}"],
        }

    def review_node(state):
        by_id = {s.id: s for s in state["plan"].subtasks}
        approved, feedback, attempts = dict(state["approved"]), dict(state["feedback"]), dict(state["attempts"])
        events = list(state["events"])
        for sid, cand in state["candidates"].items():
            if not cand["completed"]:
                verdict = ReviewVerdict(
                    score=1, approved=False,
                    feedback="Specialist did not finish within its step limit.", issues=["incomplete"],
                )
            else:
                verdict = reviewer(by_id[sid], cand["answer"], cand["summary"])
            if verdict.approved:
                approved[sid] = cand["answer"]
                feedback.pop(sid, None)
                events.append(f"{sid} approved (score {verdict.score})")
            else:
                feedback[sid] = verdict.feedback
                attempts[sid] = attempts.get(sid, 0) + 1
                events.append(f"{sid} rejected (attempt {attempts[sid]}): {verdict.feedback}")
        return {"approved": approved, "feedback": feedback, "attempts": attempts,
                "candidates": {}, "events": events}

    def after_review(state):
        subs = state["plan"].subtasks
        if all(s.id in state["approved"] for s in subs):
            return "synthesize"
        if any(state["attempts"].get(s.id, 0) >= max_attempts and s.id not in state["approved"] for s in subs):
            return "escalate"
        return "execute"

    def synthesize_node(state):
        answer = synthesizer(state["task"], state["plan"], state["approved"])
        return {"final_answer": answer, "events": state["events"] + ["synthesized final answer"]}

    def escalate_node(state):
        # Stub: replaced by the real human approval queue in the human-in-the-loop phase.
        low = state["plan"].confidence < min_confidence
        reason = "low plan confidence" if low else "subtask failed review repeatedly"
        return {"escalated": True, "escalation_reason": reason,
                "events": state["events"] + [f"ESCALATED: {reason}"]}

    g = StateGraph(AgentState)
    g.add_node("plan", plan_node)
    g.add_node("execute", execute_node)
    g.add_node("review", review_node)
    g.add_node("synthesize", synthesize_node)
    g.add_node("escalate", escalate_node)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", after_plan, {"execute": "execute", "escalate": "escalate"})
    g.add_edge("execute", "review")
    g.add_conditional_edges(
        "review", after_review,
        {"execute": "execute", "synthesize": "synthesize", "escalate": "escalate"},
    )
    g.add_edge("synthesize", END)
    g.add_edge("escalate", END)
    return g.compile()