import pytest

from src import builtin_tools
from src.schemas import Specialist
from src.tools import ToolRegistry


@pytest.fixture
def reg(tmp_path, monkeypatch):
    monkeypatch.setattr(builtin_tools, "WORKSPACE", tmp_path.resolve())
    r = ToolRegistry()
    builtin_tools.register_file_tools(r)
    return r


def test_write_then_read(reg):
    w = reg.call("file_write", Specialist.WRITING, path="notes/a.txt", content="hello")
    assert w.success
    r = reg.call("file_read", Specialist.RESEARCH, path="notes/a.txt")
    assert r.success and r.output["content"] == "hello"


def test_path_traversal_blocked(reg):
    log = reg.call("file_read", Specialist.RESEARCH, path="../secret.txt")
    assert not log.success and "PermissionError" in log.error


def test_research_cannot_write(reg):
    log = reg.call("file_write", Specialist.RESEARCH, path="a.txt", content="x")
    assert not log.success


def test_code_exec_runs_and_hides_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr(builtin_tools, "WORKSPACE", tmp_path.resolve())
    monkeypatch.setenv("GOOGLE_API_KEY", "secret123")
    r = ToolRegistry()
    builtin_tools.register_code_exec(r)
    ok = r.call("code_exec", Specialist.CODE_EXECUTION, code="print(2+3)")
    assert ok.success and ok.output["stdout"].strip() == "5"
    leak = r.call(
        "code_exec",
        Specialist.CODE_EXECUTION,
        code="import os; print(os.environ.get('GOOGLE_API_KEY'))",
    )
    assert leak.output["stdout"].strip() == "None"


def test_code_exec_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(builtin_tools, "WORKSPACE", tmp_path.resolve())
    r = ToolRegistry()
    builtin_tools.register_code_exec(r)
    log = r.call(
        "code_exec", Specialist.CODE_EXECUTION, code="while True: pass", timeout_s=2
    )
    assert log.output["exit_code"] == -1

import sqlite3


def _db_registry(tmp_path, monkeypatch):
    monkeypatch.setattr(builtin_tools, "WORKSPACE", tmp_path.resolve())
    conn = sqlite3.connect(tmp_path / "app.db")
    conn.execute("CREATE TABLE users (id INTEGER, name TEXT)")
    conn.execute("INSERT INTO users VALUES (1, 'Asha'), (2, 'Ravi')")
    conn.commit()
    conn.close()
    r = ToolRegistry()
    builtin_tools.register_db_query(r)
    return r


def test_db_select_works(tmp_path, monkeypatch):
    r = _db_registry(tmp_path, monkeypatch)
    log = r.call("db_query", Specialist.DATA_ANALYSIS, sql="SELECT * FROM users")
    assert log.success and log.output["row_count"] == 2


def test_db_write_blocked(tmp_path, monkeypatch):
    r = _db_registry(tmp_path, monkeypatch)
    log = r.call("db_query", Specialist.DATA_ANALYSIS, sql="DROP TABLE users")
    assert not log.success and "PermissionError" in log.error


def test_db_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(builtin_tools, "WORKSPACE", tmp_path.resolve())
    r = ToolRegistry()
    builtin_tools.register_db_query(r)
    assert not r.call("db_query", Specialist.DATA_ANALYSIS, sql="SELECT 1").success

def _api_registry():
    r = ToolRegistry()
    builtin_tools.register_api_call(r)
    return r


def test_api_blocks_localhost():
    log = _api_registry().call(
        "api_call", Specialist.RESEARCH, url="http://127.0.0.1:8000/x"
    )
    assert not log.success and "PermissionError" in log.error


def test_api_blocks_non_http_scheme():
    log = _api_registry().call("api_call", Specialist.RESEARCH, url="file:///etc/passwd")
    assert not log.success and "PermissionError" in log.error


def test_api_writing_specialist_denied():
    log = _api_registry().call(
        "api_call", Specialist.WRITING, url="https://api.github.com"
    )
    assert not log.success


def test_default_registry_has_all_tools():
    reg = builtin_tools.build_default_registry()
    names = {t.name for s in Specialist for t in reg.tools_for(s)}
    assert names == {
        "file_read", "file_write", "web_search", "code_exec", "db_query", "api_call",
    }