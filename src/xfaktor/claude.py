import asyncio
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

import anthropic
from anthropic.lib.streaming import BetaAsyncMessageStreamManager
from pydantic import BaseModel

from xfaktor import config
from xfaktor.config import CLAUDE_PRICES_USD_PER_MTOK, WEB_SEARCH_USD

T = TypeVar("T", bound=BaseModel)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class RefusalError(RuntimeError):
    pass


class Claude:
    def __init__(
        self,
        progress: Callable[[str, int], None] | None = None,
        signal: Callable[[], None] | None = None,
        record: Callable[..., None] | None = None,
    ) -> None:
        self.signal = signal
        self.record = record
        self.client = anthropic.AsyncAnthropic(max_retries=0)
        self.progress = progress

    @contextmanager
    def monitor(self, stream) -> Iterator[None]:
        signal = self.signal
        if signal is None:
            yield
            return
        loop = asyncio.get_running_loop()
        received = stream.response.num_bytes_downloaded
        signal()

        def sample() -> None:
            nonlocal received, timer
            current = stream.response.num_bytes_downloaded
            if current > received:
                received = current
                signal()
            timer = loop.call_later(1, sample)

        timer = loop.call_later(1, sample)
        try:
            yield
        finally:
            timer.cancel()

    async def receive(self, manager: BetaAsyncMessageStreamManager):
        count = 0
        if self.progress:
            self.progress("Warte auf Claude", count)
        loop = asyncio.get_running_loop()
        deadline = asyncio.timeout(config.CLAUDE_IDLE_SECONDS)
        try:
            async with deadline, manager as stream:
                with self.monitor(stream):
                    async for event in stream:
                        if event.type == "message_start":
                            phase = "Anfrage angenommen"
                        elif event.type == "thinking":
                            phase = "Claude arbeitet"
                        elif event.type == "text" and event.text:
                            phase = "Antwort"
                            count += len(event.text)
                        elif event.type in ("content_block_start", "input_json", "content_block_stop", "message_delta"):
                            phase = "Claude arbeitet"
                        else:
                            continue
                        deadline.reschedule(loop.time() + config.CLAUDE_IDLE_SECONDS)
                        if self.progress:
                            self.progress(phase, count)
                    return await stream.get_final_message()
        except TimeoutError:
            if not deadline.expired():
                raise
            raise TimeoutError(f"Claude blieb {config.CLAUDE_IDLE_SECONDS} Sekunden ohne Fortschritt") from None

    def trace(self, model: str, effort: str, system: str, content: Any, message: Any, started: float) -> None:
        if self.record is None:
            return
        self.record(
            "claude",
            model=model,
            answered_by=message.model,
            effort=effort,
            seconds=round(time.monotonic() - started, 1),
            usd=round(self.cost(model, message.usage), 6),
            stop_reason=message.stop_reason,
            system=system,
            content=content,
            response="".join(block.text for block in message.content if block.type == "text"),
        )

    async def structured(
        self,
        model: str,
        effort: str,
        system: str,
        content: str | list[dict[str, Any]],
        output: type[T],
        max_tokens: int = 128000,
    ) -> tuple[T, float]:
        started = time.monotonic()
        manager = self.client.beta.messages.stream(
            model=model,
            max_tokens=max_tokens,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": effort},
            output_format=output,
            system=system,
            messages=[{"role": "user", "content": content}],
        )
        message = await self.receive(manager)
        self.trace(model, effort, system, content, message, started)
        if message.stop_reason == "refusal":
            raise RefusalError(f"{model} hat abgelehnt: {message.stop_details}")
        if message.stop_reason == "max_tokens":
            raise RuntimeError(f"{model} hat max_tokens erreicht")
        parsed = message.parsed_output
        if parsed is None:
            raise RuntimeError(f"{model} hat keine gültige Struktur geliefert")
        return parsed, self.cost(model, message.usage)

    async def text(
        self,
        model: str,
        effort: str,
        system: str,
        content: str,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 128000,
    ) -> tuple[str, float]:
        messages: list[dict[str, Any]] = [{"role": "user", "content": content}]
        total = 0.0
        for _ in range(10):
            started = time.monotonic()
            manager = self.client.beta.messages.stream(
                model=model,
                max_tokens=max_tokens,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                output_config={"effort": effort},
                system=system,
                messages=messages,
                **({"tools": tools} if tools else {}),
            )
            message = await self.receive(manager)
            self.trace(model, effort, system, content, message, started)
            total += self.cost(model, message.usage)
            if message.stop_reason == "refusal":
                raise RefusalError(f"{model} hat abgelehnt: {message.stop_details}")
            if message.stop_reason == "max_tokens":
                raise RuntimeError(f"{model} hat max_tokens erreicht")
            if message.stop_reason == "pause_turn":
                messages.append({"role": "assistant", "content": message.content})
                continue
            text = "".join(block.text for block in message.content if block.type == "text").strip()
            if not text:
                raise RuntimeError(f"{model} hat keinen Text geliefert")
            return text, total
        raise RuntimeError(f"{model} hat nach zehn Fortsetzungen nicht abgeschlossen")

    @staticmethod
    def cost(model: str, usage: Any) -> float:
        input_price, output_price = CLAUDE_PRICES_USD_PER_MTOK[model]
        input_tokens = (
            usage.input_tokens
            + (usage.cache_creation_input_tokens or 0) * 1.25
            + (usage.cache_read_input_tokens or 0) * 0.1
        )
        searches = getattr(getattr(usage, "server_tool_use", None), "web_search_requests", 0) or 0
        tokens = (input_tokens * input_price + usage.output_tokens * output_price) / 1_000_000
        return tokens + searches * WEB_SEARCH_USD
