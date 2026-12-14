import asyncio
import os
from pathlib import Path

import httpx

from xfaktor.config import IMAGE_MODEL, VIDEO_MODEL, VIDEO_RESOLUTION
from xfaktor.media import data_url

API = "https://openrouter.ai/api/v1"
POLL_SECONDS = 15
TRANSIENT_STATUS = {401, 402, 408, 429}


class VideoRejected(RuntimeError):
    pass


class OpenRouter:
    def __init__(self) -> None:
        self.client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}, timeout=300
        )
        self.plain = httpx.AsyncClient(follow_redirects=True, timeout=300)

    async def close(self) -> None:
        await self.client.aclose()
        await self.plain.aclose()

    async def image(self, prompt: str, references: list[Path], resolution: str, target: Path) -> float:
        body = {
            "model": IMAGE_MODEL,
            "prompt": prompt,
            "resolution": resolution,
            "aspect_ratio": "16:9",
            "response_format": "url",
        }
        if references:
            body["input_references"] = [{"type": "image_url", "image_url": {"url": data_url(p)}} for p in references]
        response = await self.client.post(f"{API}/images", json=body)
        if response.is_error:
            raise RuntimeError(f"Bildgenerierung fehlgeschlagen: {response.status_code} {response.text}")
        result = response.json()
        download = await self.plain.get(result["data"][0]["url"])
        download.raise_for_status()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(download.content)
        return (result.get("usage") or {}).get("cost") or 0.0

    async def submit_video(self, prompt: str, first_frame: Path, seconds: int) -> str:
        body = {
            "model": VIDEO_MODEL,
            "prompt": prompt,
            "duration": seconds,
            "resolution": VIDEO_RESOLUTION,
            "aspect_ratio": "16:9",
            "frame_images": [
                {"type": "image_url", "image_url": {"url": data_url(first_frame)}, "frame_type": "first_frame"}
            ],
        }
        response = await self.client.post(f"{API}/videos", json=body)
        if response.is_client_error and response.status_code not in TRANSIENT_STATUS:
            raise VideoRejected(f"Videoauftrag abgelehnt: {response.status_code} {response.text}")
        if response.is_error:
            raise RuntimeError(f"Videoauftrag fehlgeschlagen: {response.status_code} {response.text}")
        return response.json()["id"]

    async def wait_for_video(self, job_id: str, target: Path) -> float:
        while True:
            job = (await self.client.get(f"{API}/videos/{job_id}")).json()
            status = job.get("status")
            if status == "completed":
                break
            if status in ("failed", "cancelled", "expired"):
                raise VideoRejected(f"Video {job_id} {status}: {job.get('error')}")
            await asyncio.sleep(POLL_SECONDS)
        content = await self.client.get(f"{API}/videos/{job_id}/content", params={"index": 0})
        content.raise_for_status()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.content)
        return (job.get("usage") or {}).get("cost") or 0.0
