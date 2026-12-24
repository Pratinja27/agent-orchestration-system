import fakeredis

from src.memory.working import WorkingMemory


def mem(task_id="t1", client=None):
    return WorkingMemory(task_id, client=client or fakeredis.FakeRedis(decode_responses=True))


def test_plan_roundtrip():
    m = mem()
    m.set_plan({"task": "x", "subtasks": []})
    assert m.get_plan() == {"task": "x", "subtasks": []}


def test_results_and_errors():
    m = mem()
    m.save_result("s1", "out1")
    m.save_result("s2", "out2")
    m.log_error("boom")
    assert m.get_result("s1") == "out1"
    assert m.all_results() == {"s1": "out1", "s2": "out2"}
    assert m.errors() == ["boom"]


def test_ttl_is_set():
    m = mem()
    m.set_plan({"a": 1})
    assert m.r.ttl("task:t1:plan") > 0


def test_clear_only_removes_this_task():
    client = fakeredis.FakeRedis(decode_responses=True)
    a, b = mem("a", client), mem("b", client)
    a.save_result("s1", "x")
    b.save_result("s1", "y")
    a.clear()
    assert a.all_results() == {} and b.all_results() == {"s1": "y"}