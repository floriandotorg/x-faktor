from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from xfaktor.config import CLAUDE_PRICES_USD_PER_MTOK

T = TypeVar("T", bound=BaseModel)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class RefusalError(RuntimeError):
    pass


class Claude:
    def __init__(self) -> None:
        self.client = anthropic.AsyncAnthropic()

    async def structured(
        self,
        model: str,
        effort: str,
        system: str,
        content: str | list[dict[str, Any]],
        output: type[T],
        max_tokens: int = 64000,
    ) -> tuple[T, float]:
        async with self.client.beta.messages.stream(
            model=model,
            max_tokens=max_tokens,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": effort},
            output_format=output,
            system=system,
            messages=[{"role": "user", "content": content}],
        ) as stream:
            message = await stream.get_final_message()
        if message.stop_reason == "refusal":
            raise RefusalError(f"{model} hat abgelehnt: {message.stop_details}")
        if message.stop_reason == "max_tokens":
            raise RuntimeError(f"{model} hat max_tokens erreicht")
        parsed = message.parsed_output
        if parsed is None:
            raise RuntimeError(f"{model} hat keine gültige Struktur geliefert")
        return parsed, self.cost(model, message.usage)

    @staticmethod
    def cost(model: str, usage: Any) -> float:
        input_price, output_price = CLAUDE_PRICES_USD_PER_MTOK[model]
        input_tokens = (
            usage.input_tokens
            + (usage.cache_creation_input_tokens or 0) * 1.25
            + (usage.cache_read_input_tokens or 0) * 0.1
        )
        return (input_tokens * input_price + usage.output_tokens * output_price) / 1_000_000
