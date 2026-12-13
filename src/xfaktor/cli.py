import argparse
import asyncio
import json
import secrets
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from xfaktor import config
from xfaktor.pipeline import STAGES, Pipeline, estimate_summary
from xfaktor.planning import usd_to_eur
from xfaktor.state import EpisodeState, latest_unfinished, unfinished
from xfaktor.tui import LiveUI, create_ui

COMMANDS = {"run", "new", "render", "redo", "status", "list", "cleanup-voices", "selftest", "demo", "-h", "--help"}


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


def confirm_new_episode(episodes_dir: Path, assume_yes: bool, ask: Callable[[str], str] = input) -> None:
    waiting = unfinished(episodes_dir)
    if not waiting or assume_yes:
        return
    print("Achtung, es sind noch Folgen im Backofen:")
    for directory in waiting:
        screenplay = json.loads((directory / "state.json").read_text()).get("screenplay") or {}
        print(f"  {directory.name}  {screenplay.get('title', '(noch ohne Drehbuch)')}")
    print(f"Fortsetzen mit: uv run xfaktor --episode {waiting[0].name}")
    try:
        answer = ask("Wirklich eine neue Folge starten? [j/N] ")
    except EOFError:
        raise SystemExit("Keine neue Folge gestartet. Ohne Rückfrage geht es mit --yes.")
    if answer.strip().lower() not in ("j", "ja", "y", "yes"):
        raise SystemExit("Keine neue Folge gestartet.")


def create_episode(theme: str, research: bool, lipsync: bool) -> EpisodeState:
    state = EpisodeState(config.EPISODES_DIR / f"{datetime.now():%Y-%m-%d-%H%M}-{secrets.token_hex(2)}")
    state.set("brief", {"theme": theme, "research": research, "lipsync": lipsync})
    print(f"Neue Folge: {state.directory.name}" + (f"\nVorgabe: {theme}" if theme else ""))
    return state


async def run_pipeline(state: EpisodeState, args: argparse.Namespace) -> None:
    ui = create_ui(state, stop_after=args.stop_after, plain=args.plain)
    pipeline = Pipeline(state, ui=ui)
    try:
        async with ui:
            try:
                await pipeline.run(args.stop_after)
            finally:
                await pipeline.close()
    except Exception as error:
        raise SystemExit(f"\nAbgebrochen: {error}\nEinfach erneut 'uv run xfaktor' aufrufen, dann geht es dort weiter.")
    if isinstance(ui, LiveUI):
        if output := state.get("output"):
            print(f"Fertige Folge: {state.file(output)}")
        elif state.file("drehbuch.md").exists():
            print(f"Drehbuch: {state.file('drehbuch.md')}")


async def run(args: argparse.Namespace) -> None:
    theme = resolve_theme(args.idea, args.theme)
    if args.episode:
        state = episode_state(args.episode)
    elif theme or args.research:
        confirm_new_episode(config.EPISODES_DIR, args.yes)
        state = create_episode(theme, args.research, not args.no_lipsync)
    elif directory := latest_unfinished(config.EPISODES_DIR):
        state = EpisodeState(directory)
        print(f"Setze unfertige Folge fort: {directory.name}")
    else:
        state = create_episode("", False, not args.no_lipsync)
    await run_pipeline(state, args)


async def new(args: argparse.Namespace) -> None:
    confirm_new_episode(config.EPISODES_DIR, args.yes)
    await run_pipeline(create_episode(resolve_theme(args.idea, args.theme), args.research, not args.no_lipsync), args)


async def render(args: argparse.Namespace) -> None:
    from xfaktor.render import render_episode

    state = episode_state(args.episode)
    ui = create_ui(state, stop_after="render", start_stage="render", plain=args.plain)
    async with ui:
        ui.stage_start("render")
        ui.substep("render", "scenes", "Szenenschnitt")
        output = await render_episode(state, ui=ui)
        state.set("output", str(output.relative_to(state.directory)))
        ui.mark_voices_cleaned()
        ui.stage_done("render")
        ui.finish()
    if isinstance(ui, LiveUI):
        print(f"Fertige Folge: {output}")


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
    from xfaktor.pipeline import delete_voices

    state = episode_state(args.episode)
    client = ElevenLabs()
    try:
        print(f"{await delete_voices(state, client)} Stimmen gelöscht")
    finally:
        await client.close()


async def selftest(args: argparse.Namespace) -> None:
    from xfaktor.selftest import CHECKS, run_selftest

    await run_selftest(args.checks or list(CHECKS))


async def demo(_: argparse.Namespace) -> None:
    from xfaktor.tui import run_demo

    await run_demo()


def add_run_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("idea", nargs="?", help="Optional: Thema, Idee oder kurzer Text, auch ein Pfad zu einer Textdatei")
    command.add_argument("--theme", default="", help="Zusätzliche Vorgaben für eine neue Folge")
    command.add_argument(
        "--research", action="store_true", help="Wahre Folgen auf echten, per Websuche gefundenen Fällen aufbauen"
    )
    command.add_argument("--no-lipsync", action="store_true", help="Dialogbilder ohne Lippenbewegung, nur Kamerafahrt")
    command.add_argument("--yes", action="store_true", help="Neue Folge ohne Rückfrage starten, auch wenn eine unfertig ist")
    command.add_argument("--stop-after", choices=STAGES, default="render", help="Nach dieser Stufe anhalten")
    command.add_argument("--plain", action="store_true", help="Einfache Textausgabe ohne Live-Oberfläche")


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
    command.add_argument("--plain", action="store_true", help="Einfache Textausgabe ohne Live-Oberfläche")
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

    command = commands.add_parser("demo", help="Live-Vorschau der Produktionsoberfläche ohne API-Aufrufe")
    command.set_defaults(handler=demo)
    return root


def main() -> None:
    argv = sys.argv[1:]
    if not argv or argv[0] not in COMMANDS:
        argv = ["run", *argv]
    args = parser().parse_args(argv)
    load_dotenv(config.ROOT / ".env")
    asyncio.run(args.handler(args))
