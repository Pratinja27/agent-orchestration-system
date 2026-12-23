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