import asyncio
from types import SimpleNamespace

import pytest

from xfaktor import config
from xfaktor.claude import Claude


class FakeStream:
    def __init__(self, stall: bool = False) -> None:
        self.stall = stall
        self.closed = False
        self.finished = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def __aiter__(self):
        yield SimpleNamespace(type="message_start")
        yield SimpleNamespace(type="thinking", thinking="Geheimnis")
        if self.stall:
            await asyncio.sleep(1)
        for text in ("Geheim", "nis"):
            yield SimpleNamespace(type="text", text=text)
        self.finished = True

    async def get_final_message(self):
        assert self.finished
        return SimpleNamespace(
            stop_reason="end_turn",
            usage=SimpleNamespace(
                input_tokens=5, output_tokens=5, cache_creation_input_tokens=0, cache_read_input_tokens=0
            ),
            content=[SimpleNamespace(type="text", text="Geheimnis")],
            parsed_output="Geheimnis",
        )


def fake_claude(monkeypatch, stream, updates):
    messages = SimpleNamespace(stream=lambda **kwargs: stream)
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    monkeypatch.setattr("xfaktor.claude.anthropic.AsyncAnthropic", lambda **kwargs: client)
    return Claude(progress=lambda phase, count: updates.append((phase, count)))


@pytest.mark.parametrize("structured", [False, True])
def test_stream_reports_activity_without_content(monkeypatch, structured) -> None:
    updates = []
    stream = FakeStream()
    claude = fake_claude(monkeypatch, stream, updates)
    args = (config.WRITER_MODEL, "high", "system", "prompt")
    if structured:
        result, cost = asyncio.run(claude.structured(*args, SimpleNamespace))
    else:
        result, cost = asyncio.run(claude.text(*args))
    assert result == "Geheimnis" and cost > 0
    assert stream.closed
    assert updates[-1][1] == len(result)
    assert "Geheimnis" not in repr(updates)
    assert any("arbeitet" in phase for phase, _ in updates)


def test_idle_stream_closes_and_reports_timeout(monkeypatch) -> None:
    stream = FakeStream(stall=True)
    claude = fake_claude(monkeypatch, stream, [])
    monkeypatch.setattr(config, "CLAUDE_IDLE_SECONDS", 0.02)
    with pytest.raises(TimeoutError, match="ohne Fortschritt"):
        asyncio.run(claude.text(config.WRITER_MODEL, "high", "system", "prompt"))
    assert stream.closed


@pytest.mark.parametrize("event_type", ["ping", "text"])
def test_only_progress_extends_the_deadline(monkeypatch, event_type) -> None:
    class SlowStream(FakeStream):
        async def __aiter__(self):
            for n in range(10):
                await asyncio.sleep(0.02)
                yield SimpleNamespace(type=event_type, text=str(n))
            self.finished = True

    stream = SlowStream()
    claude = fake_claude(monkeypatch, stream, [])
    monkeypatch.setattr(config, "CLAUDE_IDLE_SECONDS", 0.12)
    call = claude.text(config.WRITER_MODEL, "high", "system", "prompt")
    if event_type == "ping":
        with pytest.raises(TimeoutError):
            asyncio.run(call)
    else:
        asyncio.run(call)
        assert stream.finished
    assert stream.closed
