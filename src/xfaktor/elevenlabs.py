import os
from pathlib import Path

import httpx

from xfaktor.config import LANGUAGE_CODE, TTS_MODEL, TTS_USD_PER_1K_CHARS, VOICE_DESIGN_MODEL

API = "https://api.elevenlabs.io/v1"


class BlockedError(RuntimeError):
    pass


class ElevenLabs:
    def __init__(self) -> None:
        self.client = httpx.AsyncClient(headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}, timeout=300)
        self.last_headers: dict[str, str] = {}

    async def close(self) -> None:
        await self.client.aclose()

    async def design_voice(self, name: str, description: str, sample_text: str, labels: dict[str, str]) -> str:
        body: dict = {"voice_description": description, "model_id": VOICE_DESIGN_MODEL}
        if len(sample_text) >= 100:
            body["text"] = sample_text[:1000]
        else:
            body["auto_generate_text"] = True
        design = await self.client.post(f"{API}/text-to-voice/design", json=body)
        if "blocked_generation" in design.text:
            raise BlockedError(f"ElevenLabs lehnt diese Stimmbeschreibung aus Sicherheitsgründen ab: {description}")
        if design.is_error:
            raise RuntimeError(f"Voice Design fehlgeschlagen: {design.status_code} {design.text}")
        self.last_headers = dict(design.headers)
        preview = design.json()["previews"][0]
        created = await self.client.post(
            f"{API}/text-to-voice",
            json={
                "voice_name": name,
                "voice_description": description,
                "generated_voice_id": preview["generated_voice_id"],
                "labels": labels,
            },
        )
        if created.is_error:
            raise RuntimeError(f"Stimme anlegen fehlgeschlagen: {created.status_code} {created.text}")
        return created.json()["voice_id"]

    async def delete_voice(self, voice_id: str) -> None:
        response = await self.client.delete(f"{API}/voices/{voice_id}")
        if response.is_error and response.status_code != 404:
            raise RuntimeError(f"Stimme löschen fehlgeschlagen: {response.status_code} {response.text}")

    async def speak(self, voice_id: str, text: str, previous_text: str, next_text: str, target: Path) -> float:
        body: dict = {"text": text, "model_id": TTS_MODEL, "language_code": LANGUAGE_CODE}
        if previous_text:
            body["previous_text"] = previous_text
        if next_text:
            body["next_text"] = next_text
        response = await self.client.post(
            f"{API}/text-to-speech/{voice_id}", params={"output_format": "mp3_44100_128"}, json=body
        )
        if response.is_error:
            raise RuntimeError(f"Sprachausgabe fehlgeschlagen: {response.status_code} {response.text}")
        self.last_headers = dict(response.headers)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(response.content)
        return len(text) / 1000 * TTS_USD_PER_1K_CHARS

    async def subscription(self) -> dict:
        response = await self.client.get(f"{API}/user/subscription")
        response.raise_for_status()
        return response.json()
