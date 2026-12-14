import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def retry(
    action: Callable[[], Awaitable[T]],
    label: str,
    attempts: int = 3,
    base_delay: float = 10.0,
    fatal: tuple[type[BaseException], ...] = (),
    notify: Callable[[str], None] = print,
    trace: Callable[..., None] | None = None,
) -> T:
    for n in range(1, attempts + 1):
        try:
            return await action()
        except fatal:
            raise
        except Exception as error:
            if trace is not None:
                trace("retry", label=label, attempt=n, error=type(error).__name__, message=str(error))
            if n == attempts:
                raise
            delay = base_delay * 2 ** (n - 1)
            notify(f"{label}: Versuch {n} fehlgeschlagen ({type(error).__name__}). Neuer Versuch in {delay:.0f} s")
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")
