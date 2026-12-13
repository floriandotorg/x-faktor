import asyncio
import base64
from pathlib import Path


def media_type(path: Path) -> str:
    head = path.read_bytes()[:12]
    if head.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


def data_url(path: Path) -> str:
    return f"data:{media_type(path)};base64,{base64.b64encode(path.read_bytes()).decode()}"


def claude_image(path: Path) -> dict:
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": media_type(path), "data": base64.b64encode(path.read_bytes()).decode()},
    }


async def run(*args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await process.communicate()
    except asyncio.CancelledError:
        process.kill()
        await process.wait()
        raise
    if process.returncode != 0:
        raise RuntimeError(f"{args[0]} fehlgeschlagen:\n{' '.join(args)}\n{stderr.decode()[-3000:]}")
    return stdout.decode()


async def duration(path: Path) -> float:
    output = await run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path))
    return float(output.strip())
