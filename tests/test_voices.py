import asyncio
from pathlib import Path

from factories import dialogue, narration, screenplay

from xfaktor.pipeline import delete_voices, speakers_to_record
from xfaktor.state import EpisodeState

EPISODE = screenplay([narration(), dialogue([("anna", "Wer sind Sie?"), ("bert", "Das wissen Sie doch.")])])


class FakeElevenLabs:
    def __init__(self) -> None:
        self.deleted: list[str] = []

    async def delete_voice(self, voice_id: str) -> None:
        self.deleted.append(voice_id)


def test_every_speaker_needs_a_voice_before_anything_is_recorded(tmp_path: Path) -> None:
    assert speakers_to_record(EPISODE, EpisodeState(tmp_path)) == ["anna", "bert"]


def test_only_speakers_with_missing_lines_need_a_voice(tmp_path: Path) -> None:
    state = EpisodeState(tmp_path)
    state.set_artifact("line:0:0", {"path": "a"})
    state.set_artifact("line:1:0", {"path": "b"})
    assert speakers_to_record(EPISODE, state) == ["bert"]


def test_fully_recorded_episode_needs_no_voices(tmp_path: Path) -> None:
    state = EpisodeState(tmp_path)
    for key in ("line:0:0", "line:1:0", "line:1:1"):
        state.set_artifact(key, {"path": "x"})
    assert speakers_to_record(EPISODE, state) == []


def test_delete_voices_frees_the_slots_and_forgets_them(tmp_path: Path) -> None:
    state = EpisodeState(tmp_path)
    state.set_artifact("voice:anna", {"voice_id": "v1"})
    state.set_artifact("voice:bert", {"voice_id": "v2"})
    state.set_artifact("line:0:0", {"path": "a"})
    client = FakeElevenLabs()

    assert asyncio.run(delete_voices(state, client)) == 2

    assert client.deleted == ["v1", "v2"]
    assert EpisodeState(tmp_path).artifact("voice:anna") is None
    assert EpisodeState(tmp_path).artifact("line:0:0") == {"path": "a"}
