import time
from collections import defaultdict, deque
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from src.schemas import Specialist


class ToolCallLog(BaseModel):
    tool: str
    specialist: str
    inputs: dict
    output: Any = None
    error: str | None = None
    success: bool
    latency_s: float
    timestamp: float


class ToolSpec:
    def __init__(
        self,
        name: str,
        description: str,
        input_model: type[BaseModel],
        output_model: type[BaseModel],
        func: Callable[[BaseModel], dict | BaseModel],
        allowed_specialists: list[Specialist],
        rate_limit_per_min: int = 30,
    ):
        self.name = name
        self.description = description
        self.input_model = input_model
        self.output_model = output_model
        self.func = func
        self.allowed_specialists = allowed_specialists
        self.rate_limit_per_min = rate_limit_per_min


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}
        self._calls: dict[str, deque] = defaultdict(deque)
        self.logs: list[ToolCallLog] = []

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"Tool '{spec.name}' already registered")
        self._tools[spec.name] = spec

    def tools_for(self, specialist: Specialist) -> list[ToolSpec]:
        return [t for t in self._tools.values() if specialist in t.allowed_specialists]

    def _rate_limited(self, spec: ToolSpec) -> bool:
        now = time.time()
        window = self._calls[spec.name]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= spec.rate_limit_per_min:
            return True
        window.append(now)
        return False

    def call(self, name: str, specialist: Specialist, **kwargs) -> ToolCallLog:
        start = time.perf_counter()
        output, error = None, None
        spec = self._tools.get(name)
        try:
            if spec is None:
                raise KeyError(f"Unknown tool '{name}'")
            if specialist not in spec.allowed_specialists:
                raise PermissionError(f"{specialist.value} may not use '{name}'")
            if self._rate_limited(spec):
                raise RuntimeError(f"Rate limit exceeded for '{name}'")
            inputs = spec.input_model(**kwargs)
            raw = spec.func(inputs)
            result = spec.output_model.model_validate(
                raw.model_dump() if isinstance(raw, BaseModel) else raw
            )
            output = result.model_dump()
        except (KeyError, PermissionError, RuntimeError, ValidationError, Exception) as e:
            error = f"{type(e).__name__}: {e}"
        log = ToolCallLog(
            tool=name,
            specialist=specialist.value,
            inputs=kwargs,
            output=output,
            error=error,
            success=error is None,
            latency_s=round(time.perf_counter() - start, 4),
            timestamp=time.time(),
        )
        self.logs.append(log)
        return log 