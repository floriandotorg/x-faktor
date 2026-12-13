import argparse
import asyncio
import secrets
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from xfaktor import config
from xfaktor.pipeline import STAGES, Pipeline, estimate_summary
from xfaktor.planning import usd_to_eur
from xfaktor.state import EpisodeState, latest_unfinished

COMMANDS = {"run", "new", "render", "redo", "status", "list", "cleanup-voices", "selftest", "-h", "--help"}


def episode_state(episode: str | None) -> EpisodeState:
    directory = config.EPISODES_DIR / episode if episode else latest_unfinished(config.EPISODES_DIR)
    if directory is None or not (directory / "state.json").exists():
        raise SystemExit(f"Folge '{episode or 'unfertige'}' nicht gefunden in {config.EPISODES_DIR}")
    return EpisodeState(directory)


def resolve_theme(idea: str | None, theme: str) -> str:
    parts = []
    if idea:
        path = Path(idea).expanduser()
        parts.append(path.read_text().strip() if path.is_file() else idea.strip())
    if theme:
        parts.append(theme.strip())
    return "\n".join(parts)


def create_episode(theme: str, research: bool, lipsync: bool) -> EpisodeState:
    state = EpisodeState(config.EPISODES_DIR / f"{datetime.now():%Y-%m-%d-%H%M}-{secrets.token_hex(2)}")
    state.set("brief", {"theme": theme, "research": research, "lipsync": lipsync})
    print(f"Neue Folge: {state.directory.name}" + (f"\nVorgabe: {theme}" if theme else ""))
    return state


async def run_pipeline(state: EpisodeState, args: argparse.Namespace) -> None:
    pipeline = Pipeline(state)
    try:
        await pipeline.run(args.stop_after)
    except Exception as error:
        raise SystemExit(f"\nAbgebrochen: {error}\nEinfach erneut 'uv run xfaktor' aufrufen, dann geht es dort weiter.")
    finally:
        await pipeline.close()


async def run(args: argparse.Namespace) -> None:
    theme = resolve_theme(args.idea, args.theme)
    if args.episode:
        state = episode_state(args.episode)
    elif theme or args.research:
        state = create_episode(theme, args.research, not args.no_lipsync)
    elif directory := latest_unfinished(config.EPISODES_DIR):
        state = EpisodeState(directory)
        print(f"Setze unfertige Folge fort: {directory.name}")
    else:
        state = create_episode("", False, not args.no_lipsync)
    await run_pipeline(state, args)


async def new(args: argparse.Namespace) -> None:
    await run_pipeline(create_episode(resolve_theme(args.idea, args.theme), args.research, not args.no_lipsync), args)


async def render(args: argparse.Namespace) -> None:
    from xfaktor.render import render_episode

    state = episode_state(args.episode)
    output = await render_episode(state)
    state.set("output", str(output.relative_to(state.directory)))


async def redo(args: argparse.Namespace) -> None:
    state = episode_state(args.episode)
    for prefix in args.prefixes:
        if prefix == "direction":
            state.set("direction", None)
            removed = [k for p in ("keyframe:", "still:", "video:") for k in state.forget(p)]
            print(f"Regieplan und {len(removed)} abhängige Bilder und Videos verworfen")
            continue
        removed = state.forget(prefix)
        print(f"{len(removed)} Einträge verworfen: {', '.join(removed) or '-'}")
    state.set("output", None)
    print(f"Neu erzeugen mit: uv run xfaktor --episode {state.directory.name}")


async def status(args: argparse.Namespace) -> None:
    state = episode_state(args.episode)
    screenplay = state.get("screenplay")
    print(f"Folge {state.directory.name}: {'fertig, ' + state.get('output') if state.get('output') else 'unfertig'}")
    if screenplay:
        print(f"„{screenplay['title']}“: {screenplay['logline']}")
    for stage, usd in state.cost_by_stage().items():
        print(f"{stage:>8}: {usd:.2f} $")
    print(f"{'gesamt':>8}: {state.total_usd:.2f} $ ({usd_to_eur(state.total_usd, config.USD_PER_EUR):.2f} €)")
    if screenplay:
        print(f"Videoumfang: {estimate_summary(state)}")


async def list_episodes(_: argparse.Namespace) -> None:
    for path in sorted(config.EPISODES_DIR.glob("*/state.json")):
        state = EpisodeState(path.parent)
        title = (state.get("screenplay") or {}).get("title", "(noch ohne Drehbuch)")
        done = "fertig  " if state.get("output") else "unfertig"
        print(f"{path.parent.name}  {done}  {state.total_usd:5.2f} $  {title}")


async def cleanup_voices(args: argparse.Namespace) -> None:
    from xfaktor.elevenlabs import ElevenLabs

    state = episode_state(args.episode)
    client = ElevenLabs()
    try:
        for key in [k for k in state.data["artifacts"] if k.startswith("voice:")]:
            await client.delete_voice(state.artifact(key)["voice_id"])
            print(f"Stimme gelöscht: {key}")
    finally:
        await client.close()


async def selftest(args: argparse.Namespace) -> None:
    from xfaktor.selftest import CHECKS, run_selftest

    await run_selftest(args.checks or list(CHECKS))


def add_run_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("idea", nargs="?", help="Optional: Thema, Idee oder kurzer Text, auch ein Pfad zu einer Textdatei")
    command.add_argument("--theme", default="", help="Zusätzliche Vorgaben für eine neue Folge")
    command.add_argument(
        "--research", action="store_true", help="Wahre Folgen auf echten, per Websuche gefundenen Fällen aufbauen"
    )
    command.add_argument("--no-lipsync", action="store_true", help="Dialogbilder ohne Lippenbewegung, nur Kamerafahrt")
    command.add_argument("--stop-after", choices=STAGES, default="render", help="Nach dieser Stufe anhalten")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="xfaktor",
        description="Erzeugt Folgen im Stil von X-Faktor. Ohne Befehl: unfertige Folge fortsetzen oder neue starten.",
    )
    commands = root.add_subparsers(required=True)

    command = commands.add_parser("run", help="Standard: unfertige Folge fortsetzen oder neue starten")
    command.add_argument("--episode", help="Bestimmte Folge fortsetzen")
    add_run_options(command)
    command.set_defaults(handler=run)

    command = commands.add_parser("new", help="Neue Folge starten, auch wenn eine unfertige existiert")
    add_run_options(command)
    command.set_defaults(handler=new)

    command = commands.add_parser("render", help="Nur das Video neu schneiden")
    command.add_argument("episode", nargs="?")
    command.set_defaults(handler=render)

    command = commands.add_parser("redo", help="Teile verwerfen, damit sie neu erzeugt werden")
    command.add_argument("episode")
    command.add_argument("prefixes", nargs="+", help="z. B. 'video:3:' oder 'still:5:' oder 'direction'")
    command.set_defaults(handler=redo)

    command = commands.add_parser("status", help="Kosten und Stand einer Folge")
    command.add_argument("episode", nargs="?")
    command.set_defaults(handler=status)

    command = commands.add_parser("list", help="Alle Folgen auflisten")
    command.set_defaults(handler=list_episodes)

    command = commands.add_parser("cleanup-voices", help="Die Stimmen einer Folge bei ElevenLabs löschen")
    command.add_argument("episode")
    command.set_defaults(handler=cleanup_voices)

    command = commands.add_parser("selftest", help="APIs mit minimalen Kosten prüfen")
    command.add_argument("checks", nargs="*", choices=["elevenlabs", "claude", "openrouter"])
    command.set_defaults(handler=selftest)
    return root


def main() -> None:
    argv = sys.argv[1:]
    if not argv or argv[0] not in COMMANDS:
        argv = ["run", *argv]
    args = parser().parse_args(argv)
    load_dotenv(config.ROOT / ".env")
    asyncio.run(args.handler(args))
