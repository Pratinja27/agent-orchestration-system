import json
import os

import redis

DEFAULT_TTL_S = 3600  # safety net: auto-expire after 1 hour


def get_redis():
    return redis.Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True
    )


class WorkingMemory:
    """Short-term memory shared by all agents, scoped to a single task."""

    def __init__(self, task_id: str, client=None, ttl_s: int = DEFAULT_TTL_S):
        self.task_id = task_id
        self.r = client or get_redis()
        self.ttl_s = ttl_s

    def _key(self, part: str) -> str:
        return f"task:{self.task_id}:{part}"

    def _touch(self, key: str) -> None:
        self.r.expire(key, self.ttl_s)

    def set_plan(self, plan: dict) -> None:
        self.r.set(self._key("plan"), json.dumps(plan), ex=self.ttl_s)

    def get_plan(self) -> dict | None:
        raw = self.r.get(self._key("plan"))
        return json.loads(raw) if raw else None

    def save_result(self, subtask_id: str, output: str) -> None:
        key = self._key("results")
        self.r.hset(key, subtask_id, output)
        self._touch(key)

    def get_result(self, subtask_id: str) -> str | None:
        return self.r.hget(self._key("results"), subtask_id)

    def all_results(self) -> dict[str, str]:
        return self.r.hgetall(self._key("results"))

    def log_error(self, message: str) -> None:
        key = self._key("errors")
        self.r.rpush(key, message)
        self._touch(key)

    def errors(self) -> list[str]:
        return self.r.lrange(self._key("errors"), 0, -1)

    def clear(self) -> None:
        keys = list(self.r.scan_iter(match=f"task:{self.task_id}:*"))
        if keys:
            self.r.delete(*keys)