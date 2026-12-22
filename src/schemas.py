from enum import Enum

from pydantic import BaseModel, Field, model_validator


class Specialist(str, Enum):
    RESEARCH = "research"
    DATA_ANALYSIS = "data_analysis"
    WRITING = "writing"
    CODE_EXECUTION = "code_execution"


class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Subtask(BaseModel):
    id: str
    description: str
    specialist: Specialist
    required_inputs: list[str] = Field(default_factory=list)
    expected_output: str
    complexity: Complexity
    depends_on: list[str] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    task: str
    subtasks: list[Subtask] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_graph(self):
        ids = [s.id for s in self.subtasks]
        if len(ids) != len(set(ids)):
            raise ValueError("Subtask ids must be unique")
        id_set = set(ids)
        for s in self.subtasks:
            for dep in s.depends_on:
                if dep not in id_set:
                    raise ValueError(f"{s.id} depends on unknown subtask '{dep}'")
                if dep == s.id:
                    raise ValueError(f"{s.id} cannot depend on itself")
        # cycle check (Kahn's algorithm)
        indegree = {s.id: len(s.depends_on) for s in self.subtasks}
        ready = [i for i, d in indegree.items() if d == 0]
        visited = 0
        while ready:
            node = ready.pop()
            visited += 1
            for s in self.subtasks:
                if node in s.depends_on:
                    indegree[s.id] -= 1
                    if indegree[s.id] == 0:
                        ready.append(s.id)
        if visited != len(self.subtasks):
            raise ValueError("Plan contains a dependency cycle")
        return self