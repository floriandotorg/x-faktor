import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any

SCOPE: ContextVar[str] = ContextVar("trace_scope", default="")


@contextmanager
def scope(key: str) -> Iterator[None]:
    token = SCOPE.set(key)
    try:
        yield
    finally:
        SCOPE.reset(token)


def readable(value: Any) -> Any:
    if isinstance(value, dict):
        if value.get("type") == "image":
            return {"type": "image"}
        return {key: readable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [readable(item) for item in value]
    return value


def record(directory: Path, kind: str, **fields: Any) -> None:
    path = directory / "debug" / "calls.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": datetime.now().isoformat(timespec="seconds"), "kind": kind, "key": SCOPE.get(), **readable(fields)}
    with path.open("a") as file:
        file.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
