import os

import httpx

from xfaktor import config
from xfaktor.claude import Claude
from xfaktor.elevenlabs import ElevenLabs
from xfaktor.media import duration
from xfaktor.models import ImageCheck

SAMPLE = (
    "Es war der Sommer, in dem die Kassette auftauchte. Niemand im Dorf wusste, woher sie kam, "
    "und niemand wollte darüber reden. Ich hätte sie liegen lassen sollen."
)
LINE = (
    "[quietly] Ich habe die Kassette nie wieder angerührt. [pause] Aber manchmal, nachts... "
    "[clock ticking] [whispers] höre ich sie trotzdem. [gasps] Da. Hörst du das?"
)


def cost_headers(headers: dict[str, str]) -> str:
    relevant = {k: v for k, v in headers.items() if "character" in k.lower() or "cost" in k.lower()}
    return ", ".join(f"{k}={v}" for k, v in relevant.items()) or "keine Kosten-Header"


async def check_elevenlabs() -> None:
    client = ElevenLabs()
    try:
        subscription = await client.subscription()
        print(
            f"Abo: {subscription.get('tier')}, Zeichen {subscription.get('character_count')}/"
            f"{subscription.get('character_limit')}, Stimmplätze {subscription.get('voice_slots_used')}/"
            f"{subscription.get('voice_limit')}"
        )
        voice_id = await client.design_voice(
            name="xfaktor selftest",
            description="A calm woman in her forties with a warm, slightly husky voice and a hint of unease. "
            f"Native {config.LANGUAGE} speaker without accent.",
            sample_text=SAMPLE,
            labels={"project": "xfaktor", "episode": "selftest"},
        )
        print(f"Voice Design ({config.VOICE_DESIGN_MODEL}) ok, {cost_headers(client.last_headers)}")
        try:
            target = config.ROOT / "selftest" / "stimme.mp3"
            await client.speak(voice_id, LINE, SAMPLE, "", target)
            print(f"Sprachausgabe ({config.TTS_MODEL}) ok: {await duration(target):.1f} s, {cost_headers(client.last_headers)}")
            print(f"Zum Anhören: {target}")
        finally:
            await client.delete_voice(voice_id)
            print("Teststimme wieder gelöscht")
    finally:
        await client.close()


async def check_claude() -> None:
    claude = Claude()
    for model in (config.DIRECTOR_MODEL, config.WRITER_MODEL):
        result, cost = await claude.structured(
            model, "low", "Answer briefly.", "Is the sky usually blue on a clear day? Set ok accordingly.", ImageCheck, 2000
        )
        print(f"{model} ok (Antwort ok={result.ok}, {cost:.4f} $)")


async def check_openrouter() -> None:
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}) as client:
        videos = (await client.get("https://openrouter.ai/api/v1/videos/models", timeout=60)).json()["data"]
    ids = {m["id"] for m in videos}
    print(f"OpenRouter ok, {config.VIDEO_MODEL} {'verfügbar' if config.VIDEO_MODEL in ids else 'NICHT verfügbar'}")


CHECKS = {"elevenlabs": check_elevenlabs, "claude": check_claude, "openrouter": check_openrouter}


async def run_selftest(names: list[str]) -> None:
    failed = []
    for name in names:
        print(f"\n== {name} ==")
        try:
            await CHECKS[name]()
        except Exception as error:
            failed.append(name)
            print(f"FEHLER: {error}")
    print(f"\n{'Alles ok' if not failed else 'Fehlgeschlagen: ' + ', '.join(failed)}")
