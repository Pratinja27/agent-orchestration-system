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