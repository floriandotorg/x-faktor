import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def unfinished(episodes_dir: Path) -> list[Path]:
    return [
        path.parent
        for path in sorted(episodes_dir.glob("*/state.json"), reverse=True)
        if not json.loads(path.read_text()).get("output")
    ]


def latest_unfinished(episodes_dir: Path) -> Path | None:
    return next(iter(unfinished(episodes_dir)), None)


class EpisodeState:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.path = directory / "state.json"
        self.data: dict[str, Any] = (
            json.loads(self.path.read_text()) if self.path.exists() else {"artifacts": {}, "costs": []}
        )

    def save(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))
        temporary.replace(self.path)

    def get(self, key: str) -> Any:
        return self.data.get(key)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()

    def artifact(self, key: str) -> dict[str, Any] | None:
        return self.data["artifacts"].get(key)

    def set_artifact(self, key: str, value: dict[str, Any]) -> None:
        self.data["artifacts"][key] = value
        self.save()

    def forget(self, prefix: str) -> list[str]:
        removed = sorted(k for k in self.data["artifacts"] if k.startswith(prefix))
        for key in removed:
            del self.data["artifacts"][key]
        self.save()
        return removed

    def add_cost(self, stage: str, item: str, usd: float | None) -> None:
        self.data["costs"].append({"stage": stage, "item": item, "usd": usd or 0.0})
        self.save()

    @property
    def total_usd(self) -> float:
        return round(sum(c["usd"] for c in self.data["costs"]), 6)

    def cost_by_stage(self) -> dict[str, float]:
        totals: dict[str, float] = defaultdict(float)
        for cost in self.data["costs"]:
            totals[cost["stage"]] += cost["usd"]
        return {stage: round(usd, 6) for stage, usd in totals.items()}

    def file(self, relative: str) -> Path:
        return self.directory / relative
