from __future__ import annotations

from collections import defaultdict
from typing import Any


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, Any] = {}
        self.lists: dict[str, list[Any]] = defaultdict(list)

    def ping(self) -> bool:
        return True

    def set(self, key: str, value: Any, *, nx: bool = False, ex: int | None = None) -> bool:
        if nx and key in self.values:
            return False
        self.values[key] = value
        return True

    def get(self, key: str) -> Any:
        return self.values.get(key)

    def setex(self, key: str, seconds: int, value: Any) -> None:
        self.values[key] = value

    def delete(self, key: str) -> int:
        return int(self.values.pop(key, None) is not None)

    def incr(self, key: str) -> int:
        self.values[key] = int(self.values.get(key, 0)) + 1
        return self.values[key]

    def expire(self, key: str, seconds: int) -> bool:
        return key in self.values

    def rpush(self, key: str, value: Any) -> int:
        self.lists[key].append(value)
        return len(self.lists[key])

    def lpush(self, key: str, value: Any) -> int:
        self.lists[key].insert(0, value)
        return len(self.lists[key])

    def brpoplpush(self, source: str, destination: str, timeout: int = 0) -> Any:
        if not self.lists[source]:
            return None
        value = self.lists[source].pop()
        self.lists[destination].insert(0, value)
        return value

    def rpoplpush(self, source: str, destination: str) -> Any:
        return self.brpoplpush(source, destination)

    def lrange(self, key: str, start: int, end: int) -> list[Any]:
        values = self.lists[key]
        stop = None if end == -1 else end + 1
        return values[start:stop]

    def lrem(self, key: str, count: int, value: Any) -> int:
        values = self.lists[key]
        matching = [index for index, item in enumerate(values) if item == value]
        if count < 0:
            matching.reverse()
            matching = matching[: abs(count)]
        elif count > 0:
            matching = matching[:count]
        for index in reversed(matching):
            del values[index]
        return len(matching)

    def eval(self, script: str, numkeys: int, *args: Any) -> Any:
        keys = args[:numkeys]
        values = args[numkeys:]
        if "return {ARGV[1], 1}" in script:
            existing = self.get(keys[0])
            if existing is not None:
                return [existing, 0]
            job_id, payload, ttl = values
            self.set(keys[0], job_id, ex=int(ttl))
            self.rpush(keys[1], payload)
            self.setex(keys[2], int(ttl), "QUEUED")
            return [job_id, 1]
        if "redis.call('RPUSH', KEYS[2], ARGV[1])" in script:
            raw_job, ttl = values
            self.lrem(keys[0], 1, raw_job)
            self.rpush(keys[1], raw_job)
            self.setex(keys[2], int(ttl), "QUEUED")
            return 1
        if "redis.call('LPUSH', KEYS[2], ARGV[1])" in script and "SETEX" in script:
            raw_job, ttl = values
            self.lrem(keys[0], 1, raw_job)
            self.lpush(keys[1], raw_job)
            self.setex(keys[2], int(ttl), "DEAD_LETTER")
            return 1
        if "redis.call('LREM', KEYS[1], 1, ARGV[1]) > 0" in script:
            (raw_job,) = values
            if self.lrem(keys[0], 1, raw_job):
                return self.lpush(keys[1], raw_job)
            return 0
        if "redis.call('EXPIRE'" in script:
            owner, _ttl = values
            return int(self.get(keys[0]) == owner)
        if "redis.call('DEL'" in script:
            (owner,) = values
            if self.get(keys[0]) == owner:
                self.delete(keys[0])
                return 1
            return 0
        raise AssertionError(f"Unhandled Redis script: {script}")
