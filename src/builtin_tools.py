from pathlib import Path

from pydantic import BaseModel

from src.schemas import Specialist
from src.tools import ToolRegistry, ToolSpec

WORKSPACE = Path("workspace").resolve()


def _safe_path(rel: str) -> Path:
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    p = (WORKSPACE / rel).resolve()
    if not p.is_relative_to(WORKSPACE):
        raise PermissionError("Path escapes workspace")
    return p


class FileReadIn(BaseModel):
    path: str


class FileReadOut(BaseModel):
    content: str


class FileWriteIn(BaseModel):
    path: str
    content: str


class FileWriteOut(BaseModel):
    path: str
    bytes_written: int


def _file_read(i: FileReadIn) -> dict:
    return {"content": _safe_path(i.path).read_text(encoding="utf-8")}


def _file_write(i: FileWriteIn) -> dict:
    p = _safe_path(i.path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(i.content, encoding="utf-8")
    return {"path": i.path, "bytes_written": len(i.content.encode("utf-8"))}


def register_file_tools(reg: ToolRegistry) -> None:
    reg.register(
        ToolSpec(
            name="file_read",
            description="Read a text file from the workspace",
            input_model=FileReadIn,
            output_model=FileReadOut,
            func=_file_read,
            allowed_specialists=list(Specialist),
        )
    )
    reg.register(
        ToolSpec(
            name="file_write",
            description="Write a text file into the workspace",
            input_model=FileWriteIn,
            output_model=FileWriteOut,
            func=_file_write,
            allowed_specialists=[
                Specialist.DATA_ANALYSIS,
                Specialist.WRITING,
                Specialist.CODE_EXECUTION,
            ],
        )
    )

class WebSearchIn(BaseModel):
    query: str
    max_results: int = 5


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


class WebSearchOut(BaseModel):
    results: list[SearchResult]


def _web_search(i: WebSearchIn) -> dict:
    from ddgs import DDGS

    hits = DDGS().text(i.query, max_results=i.max_results)
    return {
        "results": [
            {"title": h.get("title", ""), "url": h.get("href", ""), "snippet": h.get("body", "")}
            for h in hits
        ]
    }


def register_web_search(reg: ToolRegistry) -> None:
    reg.register(
        ToolSpec(
            name="web_search",
            description="Search the web and return titles, URLs and snippets",
            input_model=WebSearchIn,
            output_model=WebSearchOut,
            func=_web_search,
            allowed_specialists=[Specialist.RESEARCH],
            rate_limit_per_min=10,
        )
    )



import subprocess
import sys


class CodeExecIn(BaseModel):
    code: str
    timeout_s: int = 10


class CodeExecOut(BaseModel):
    stdout: str
    stderr: str
    exit_code: int


def _code_exec(i: CodeExecIn) -> dict:
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    safe_env = {"PATH": "", "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", i.code],
            cwd=WORKSPACE,
            env=safe_env,
            capture_output=True,
            text=True,
            timeout=min(i.timeout_s, 30),
        )
        return {
            "stdout": proc.stdout[:5000],
            "stderr": proc.stderr[:5000],
            "exit_code": proc.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Execution timed out", "exit_code": -1}


def register_code_exec(reg: ToolRegistry) -> None:
    reg.register(
        ToolSpec(
            name="code_exec",
            description="Run Python code in a sandboxed subprocess and return stdout/stderr",
            input_model=CodeExecIn,
            output_model=CodeExecOut,
            func=_code_exec,
            allowed_specialists=[Specialist.CODE_EXECUTION, Specialist.DATA_ANALYSIS],
            rate_limit_per_min=20,
        )
    )

import sqlite3
from typing import Any


class DBQueryIn(BaseModel):
    sql: str
    max_rows: int = 100


class DBQueryOut(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    row_count: int


def _db_query(i: DBQueryIn) -> dict:
    sql = i.sql.strip().rstrip(";").strip()
    if not sql.lower().startswith(("select", "with")) or ";" in sql:
        raise PermissionError("Only single SELECT queries are allowed")
    db = WORKSPACE / "app.db"
    if not db.exists():
        raise FileNotFoundError("workspace/app.db does not exist")
    conn = sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)
    try:
        cur = conn.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = [list(r) for r in cur.fetchmany(min(i.max_rows, 500))]
    finally:
        conn.close()
    return {"columns": cols, "rows": rows, "row_count": len(rows)}


def register_db_query(reg: ToolRegistry) -> None:
    reg.register(
        ToolSpec(
            name="db_query",
            description="Run a read-only SELECT query on the workspace SQLite database",
            input_model=DBQueryIn,
            output_model=DBQueryOut,
            func=_db_query,
            allowed_specialists=[Specialist.DATA_ANALYSIS, Specialist.RESEARCH],
            rate_limit_per_min=30,
        )
    )


import ipaddress
import socket
from typing import Literal
from urllib.parse import urlparse

import httpx


class APICallIn(BaseModel):
    url: str
    method: Literal["GET", "POST"] = "GET"
    json_body: dict | None = None
    headers: dict[str, str] = {}


class APICallOut(BaseModel):
    status_code: int
    content_type: str
    body: str


def _check_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise PermissionError("Only http/https URLs are allowed")
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror:
        raise ValueError(f"Cannot resolve host '{parsed.hostname}'")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
        ):
            raise PermissionError("Requests to private/local addresses are blocked")


def _api_call(i: APICallIn) -> dict:
    _check_public_url(i.url)
    resp = httpx.request(
        i.method,
        i.url,
        json=i.json_body,
        headers=i.headers,
        timeout=15,
        follow_redirects=False,
    )
    return {
        "status_code": resp.status_code,
        "content_type": resp.headers.get("content-type", ""),
        "body": resp.text[:5000],
    }


def register_api_call(reg: ToolRegistry) -> None:
    reg.register(
        ToolSpec(
            name="api_call",
            description="Make an HTTP GET/POST request to a public API and return the response",
            input_model=APICallIn,
            output_model=APICallOut,
            func=_api_call,
            allowed_specialists=[Specialist.RESEARCH, Specialist.DATA_ANALYSIS],
            rate_limit_per_min=20,
        )
    )


def build_default_registry() -> ToolRegistry:
    reg = ToolRegistry()
    register_file_tools(reg)
    register_web_search(reg)
    register_code_exec(reg)
    register_db_query(reg)
    register_api_call(reg)
    return reg