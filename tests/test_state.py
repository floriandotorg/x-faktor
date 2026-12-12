from pathlib import Path

from xfaktor.state import EpisodeState


def test_artifacts_and_costs_survive_reload(tmp_path: Path) -> None:
    state = EpisodeState(tmp_path)
    state.set_artifact("image:sheet:maria", {"path": "images/sheet-maria.jpg"})
    state.add_cost("images", "sheet:maria", 0.04)
    state.add_cost("video", "scene0-shot0", 0.14)

    reloaded = EpisodeState(tmp_path)

    assert reloaded.artifact("image:sheet:maria") == {"path": "images/sheet-maria.jpg"}
    assert reloaded.total_usd == 0.18
    assert reloaded.cost_by_stage() == {"images": 0.04, "video": 0.14}


def test_forget_removes_artifacts_by_prefix(tmp_path: Path) -> None:
    state = EpisodeState(tmp_path)
    state.set_artifact("video:3:0", {"path": "a"})
    state.set_artifact("video:3:1", {"path": "b"})
    state.set_artifact("video:4:0", {"path": "c"})

    removed = state.forget("video:3:")

    assert removed == ["video:3:0", "video:3:1"]
    assert state.artifact("video:3:0") is None
    assert state.artifact("video:4:0") == {"path": "c"}
