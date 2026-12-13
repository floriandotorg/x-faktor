import asyncio
from pathlib import Path
import sys
import tempfile

from rich.console import Console
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.events import Resize
from textual.widgets import Static

from xfaktor import config
from xfaktor.progress import WRITE_STEPS, ProductionTracker, format_clock
from xfaktor.state import EpisodeState

GOLD = "#ffca70"
CYAN = "#8cd9ec"
GREEN = "#6edaba"
CORAL = "#ff917e"
WHITE = "#f3f5fc"
MUTED = "#9caec6"
DIM = "#41516a"


def bar(fraction: float, width: int) -> Text:
    width = max(1, width)
    filled = min(width, round(width * fraction))
    return Text.assemble(("━" * filled, GREEN if fraction >= 1 else GOLD), ("━" * (width - filled), DIM))


def pair(left: Text, right: Text, width: int) -> Text:
    left.truncate(max(0, width - right.cell_len - 1), overflow="ellipsis")
    left.pad_right(max(0, width - left.cell_len - right.cell_len))
    return left.append_text(right)


def estimate(seconds: float) -> str:
    if seconds < 60:
        return "< 1 Min."
    return f"ca. {round(seconds / 60)} Min."


class StudioApp(App[None]):
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [("ctrl+c", "quit", "Abbrechen")]
    CSS = """
    Screen {
        background: #0c111c;
        color: #f3f5fc;
        padding: 0 2;
    }
    Static { overflow: hidden hidden; }
    #masthead, #keys { height: 1; }
    #masthead { margin: 1 0; }
    #summary {
        height: 4;
        background: #1d2b42;
        border-left: thick #ffca70;
        padding: 1 2;
    }
    #workspace { height: 13; margin-top: 1; }
    .panel {
        background: #131e30;
        border: round #334761;
        border-title-color: #8cd9ec;
        border-title-style: bold;
        padding: 0 1;
    }
    #stages { width: 34; height: 100%; margin-right: 1; }
    #focus { width: 1fr; height: 100%; }
    #scenes { height: 7; margin-top: 1; }
    #events { height: 1fr; margin-top: 1; }
    #keys { margin: 1 0; }
    .narrow { padding: 0 1; }
    .narrow #stages, .medium #scenes, #scenes.empty { display: none; }
    .short #workspace { height: 1fr; }
    .compact #masthead, .compact #keys { margin: 0; }
    .compact #summary { height: 2; padding: 0 1; }
    .compact #workspace { margin-top: 0; }
    .short #events { height: 1; margin-top: 0; border: none; }
    """

    def __init__(self, tracker: ProductionTracker) -> None:
        super().__init__()
        self.tracker = tracker
        self.started = asyncio.Event()
        self.owner: asyncio.Task | None = None
        self.panels = {name: Static(id=name) for name in ("masthead", "summary", "stages", "focus", "scenes", "events", "keys")}
        for name, title in (("stages", "Ablauf"), ("focus", "Aktuell"), ("scenes", "Szenen"), ("events", "Protokoll")):
            self.panels[name].add_class("panel")
            self.panels[name].border_title = title

    def compose(self) -> ComposeResult:
        yield self.panels["masthead"]
        yield self.panels["summary"]
        with Horizontal(id="workspace"):
            yield self.panels["stages"]
            yield self.panels["focus"]
        yield self.panels["scenes"]
        yield self.panels["events"]
        yield self.panels["keys"]

    def on_ready(self) -> None:
        self.layout_for_size(*self.size)
        self.set_interval(1, self.refresh_status)
        self.started.set()

    def on_resize(self, event: Resize) -> None:
        self.layout_for_size(*event.size)

    def layout_for_size(self, width: int, height: int) -> None:
        self.screen.set_class(width < 78 or self.tracker.stop_after == "write", "narrow")
        self.screen.set_class(height < 29, "compact")
        self.screen.set_class(height < 21, "short")
        self.screen.set_class(height < 37, "medium")
        self.call_after_refresh(self.refresh_status)

    async def action_quit(self) -> None:
        if self.owner is not None:
            self.owner.cancel()
            self.owner = None
        else:
            self.exit()

    def show_lines(self, name: str, *rows: Text) -> None:
        widget = self.panels[name]
        for row in rows:
            row.truncate(widget.content_size.width, overflow="ellipsis")
        output = Text("\n").join(rows)
        output.no_wrap = True
        output.overflow = "ellipsis"
        if widget.content != output:
            widget.update(output, layout=False)

    def refresh_status(self) -> None:
        tracker = self.tracker
        current = tracker.tracks[tracker.current_stage]
        finished = tracker.finished_at is not None
        width = self.panels["masthead"].content_size.width
        title = Text.assemble(("X-FAKTOR", f"bold {GOLD}"), ("   /   Produktion", MUTED))
        self.show_lines("masthead", pair(title, Text(f"Folge {tracker.state.directory.name}", MUTED), width))
        elapsed = format_clock(tracker.elapsed_seconds())
        eta = "Fertig" if finished else estimate(tracker.display_eta_seconds())
        if tracker.stream_idle() >= config.CLAUDE_STALL_WARNING_SECONDS and not finished:
            eta = "unklar"
        if tracker.failed_message:
            eta = "Gestoppt"
        _, cost, projected = tracker.cost_display()
        inner = self.panels["summary"].content_size.width
        fields = [
            Text.assemble(("Restzeit  ", MUTED), (eta, f"bold {GOLD}")),
            Text.assemble(("Laufzeit  ", MUTED), (elapsed, WHITE)),
            Text.assemble(("Kosten  ", MUTED), (f"{cost:.2f} €", WHITE)),
        ]
        if projected is not None:
            fields.append(Text.assemble(("Prognose  ", MUTED), (f"{projected:.2f} €", WHITE)))
        while len(fields) > 1 and sum(field.cell_len for field in fields) + 3 * (len(fields) - 1) > inner:
            fields.pop()
        gap = (inner - sum(field.cell_len for field in fields)) // max(1, len(fields) - 1)
        metrics = Text(" " * gap).join(fields)
        progress = tracker.overall_progress()
        total = Text("Gesamt  ", MUTED).append_text(bar(progress, inner - 15))
        total.append(f"  {int(progress * 100):3} %", f"bold {WHITE}")
        self.show_lines("summary", metrics, total)
        self.show_stages()
        self.show_focus()
        if self.size.height >= 37:
            self.show_scenes()
        self.show_events()
        keys = Text.assemble(("Ctrl+C ", CYAN), (" Abbrechen", MUTED))
        stage, count, _ = tracker.stage_position()
        status = "Abgeschlossen" if finished else f"Stufe {stage}/{count}  ·  {current.label}"
        self.show_lines("keys", pair(keys, Text(status, MUTED), width))

    def show_stages(self) -> None:
        rows = [Text()]
        for track in self.tracker.tracks.values():
            if not track.enabled:
                continue
            icon, color = {
                "done": ("✓", GREEN), "active": ("●", GOLD), "failed": ("!", CORAL),
            }.get(track.status, ("○", MUTED))
            left = Text(f"{icon}  ", color).append(track.label, f"bold {color}" if track.status == "active" else MUTED)
            if track.status == "done":
                right = "fertig"
            elif track.total and (track.status == "active" or track.done):
                right = f"{track.done}/{track.total}"
            else:
                right = ""
            rows.append(pair(left, Text(right, color), self.panels["stages"].content_size.width))
        self.show_lines("stages", *rows)

    def stream_rows(self) -> list[Text]:
        tracker = self.tracker
        rows = []
        idle = tracker.stream_idle()
        if idle >= config.CLAUDE_STALL_WARNING_SECONDS:
            rows.append(Text(f"{format_clock(idle)} ohne Fortschritt", f"bold {CORAL}"))
            if tracker.signal_at is not None:
                gap = tracker.clock() - tracker.signal_at
                if gap < 60:
                    rows.append(Text(f"Verbindung aktiv · vor {format_clock(gap)}", GREEN))
                else:
                    rows.append(Text(f"Kein Signal seit {format_clock(gap)}", GOLD))
            remaining = max(0, config.CLAUDE_IDLE_SECONDS - idle)
            action = "Abbruch" if tracker.stream_retries >= 2 else "erneuter Versuch"
            rows.append(Text(f"Zeitlimit in {format_clock(remaining)} · {action}", GOLD))
        else:
            phase = tracker.stream_phase
            if tracker.stream_characters:
                phase += f" · {tracker.stream_characters} Zeichen"
            rows.append(Text(phase, CYAN))
            rows.append(Text(f"Letzter Fortschritt vor {format_clock(idle)}", MUTED))
        return rows

    def show_focus(self) -> None:
        tracker = self.tracker
        track = tracker.tracks[tracker.current_stage]
        panel = self.panels["focus"]
        width, height = panel.content_size
        writing = track.name == "write"
        title = "Autorenraum" if writing else track.label
        if panel.border_title != title:
            panel.border_title = title
        if tracker.failed_message:
            self.show_lines("focus", Text("Produktion angehalten", CORAL))
            return
        if tracker.finished_at is not None:
            self.show_lines("focus", Text("✓  Produktion abgeschlossen", GREEN))
            return
        task = track.substep_label or track.subtitle
        since = track.substep_started_at if track.substep_started_at is not None else track.started_at
        duration = format_clock(tracker.clock() - since) if since is not None else ""
        headline = pair(Text(task, f"bold {WHITE}"), Text(duration, GOLD), width)
        rows = [headline]
        if writing:
            steps = Text(f"{track.done} von {track.total} Schritten erledigt", MUTED)
            if tracker.stream_retries:
                steps = Text(f"Versuch {tracker.stream_retries + 1} von 3", GOLD)
            rows.append(steps)
        if tracker.stream_at is not None:
            rows.extend(self.stream_rows())
        if writing:
            rows.append(Text())
        else:
            lanes, extra = tracker.worker_lanes()
            if track.name == "direct":
                lanes = [slot for slot in lanes if slot is not None]
            for slot in lanes:
                if slot is None:
                    rows.append(Text())
                else:
                    worker = Text("›  ", CYAN).append(slot.label, WHITE).append(f"   {slot.detail}", MUTED)
                    rows.append(pair(worker, Text(format_clock(slot.elapsed), MUTED), width))
            rows.append(Text(f"+ {extra} weitere Aufgaben" if extra else "", MUTED))
        rows.append(Text("Als Nächstes", CYAN))
        for item in tracker.whats_next()[:2]:
            rows.append(Text("→  ", DIM).append(item, WHITE))
        if writing and height >= 9 and tracker.stream_idle() < config.CLAUDE_STALL_WARNING_SECONDS:
            rows.append(Text())
            if tracker.stop_after != "write":
                remaining = estimate(tracker.stage_remaining_seconds("write"))
                rows.append(Text("Drehbuch  ·  ", MUTED).append(f"noch {remaining}", WHITE))
            if "revision" not in tracker.write_steps():
                rows.append(Text("Die Hörprobe entscheidet über eine zweite Fassung.", MUTED))
        if height > len(rows) + 1:
            rows.insert(0, Text())
        self.show_lines("focus", *rows)

    def show_scenes(self) -> None:
        cells = self.tracker.scene_cells()
        panel = self.panels["scenes"]
        panel.set_class(not cells, "empty")
        if not cells:
            return
        if panel.content_size.width == 0:
            self.call_after_refresh(self.refresh_status)
            return
        width = panel.content_size.width
        span = max(4, min(12, (width - 11) // len(cells)))
        rows = [Text(" " * 11)] + [Text(f"{name:<11}", MUTED) for name in ("Ton", "Bilder", "Video", "Lip-Sync")]
        for cell in cells[:max(1, (width - 11) // span)]:
            rows[0].append(f"{cell.number:02}".ljust(span), GREEN if cell.rendered else WHITE)
            for row, key in zip(rows[1:], ("audio", "frames", "video", "lipsync")):
                done = getattr(cell, f"{key}_done")
                total = getattr(cell, f"{key}_total")
                if total:
                    row.append_text(bar(done / total, span - 1)).append(" ")
                else:
                    row.append("·".ljust(span), DIM)
        self.show_lines("scenes", *rows)

    def show_events(self) -> None:
        height = self.panels["events"].content_size.height
        if height <= 0:
            return
        rows = []
        for entry in list(self.tracker.logs)[-height:]:
            color = {"warn": CORAL, "retry": GOLD, "milestone": CYAN, "done": GREEN}.get(entry.kind, MUTED)
            rows.append(Text(entry.timestamp + "   ", MUTED).append("•  ", color).append(entry.message, WHITE))
        self.show_lines("events", *(rows or [Text("Noch keine Meldungen in diesem Lauf", MUTED)]))


class ProductionUI:
    def __init__(self, tracker: ProductionTracker) -> None:
        self.tracker = tracker

    def __enter__(self) -> "ProductionUI":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    async def __aenter__(self) -> "ProductionUI":
        return self.__enter__()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.__exit__(exc_type, exc, tb)

    def refresh(self) -> None:
        pass

    def stage_start(self, stage: str) -> None:
        self.tracker.stage_start(stage)
        self.refresh()

    def stage_foreground(self, stage: str) -> None:
        self.tracker.stage_foreground(stage)
        self.refresh()

    def stage_done(self, stage: str) -> None:
        self.tracker.stage_done(stage)
        self.refresh()

    def substep(self, stage: str, key: str, label: str) -> None:
        self.tracker.substep(stage, key, label)
        self.refresh()

    def mark_revision_needed(self) -> None:
        self.tracker.mark_revision_needed()
        self.refresh()

    def item_done(self, stage: str, key: str = "") -> None:
        self.tracker.item_done(stage, key)
        if stage == "write" and key in WRITE_STEPS:
            elapsed = self.tracker.state.get("write_seconds") or {}
            duration = f" · {format_clock(elapsed[key])}" if key in elapsed else ""
            self.tracker.log(WRITE_STEPS[key][0] + duration, "done")
        self.refresh()

    def scene_rendered(self, scene_index: int) -> None:
        self.tracker.scene_rendered(scene_index)
        self.refresh()

    def mark_final_mix_done(self) -> None:
        self.tracker.mark_final_mix_done()
        self.refresh()

    def mark_voices_cleaned(self) -> None:
        self.tracker.mark_voices_cleaned()
        self.refresh()

    def worker_start(self, worker_id: str, stage: str, label: str, detail: str = "", pool: str = "") -> None:
        self.tracker.worker_start(worker_id, stage, label, detail, pool)
        self.refresh()

    def worker_update(self, worker_id: str, detail: str, pool: str | None = None) -> None:
        self.tracker.worker_update(worker_id, detail, pool)
        self.refresh()

    def worker_done(self, worker_id: str) -> None:
        self.tracker.worker_done(worker_id)
        self.refresh()

    def sync(self) -> None:
        self.tracker.sync_from_state()
        self.refresh()

    def log(self, message: str, kind: str = "info") -> None:
        self.tracker.log(message, kind=kind)
        self.refresh()

    def fail(self, message: str) -> None:
        self.tracker.fail(message)
        self.refresh()

    def finish(self) -> None:
        self.tracker.finish()
        self.refresh()


class PlainUI(ProductionUI):
    def stage_start(self, stage: str) -> None:
        super().stage_start(stage)
        track = self.tracker.tracks[stage]
        if not track.parallel or stage == self.tracker.current_stage:
            print(f"\n== {stage} ({track.label}) ==")

    def stage_foreground(self, stage: str) -> None:
        super().stage_foreground(stage)
        track = self.tracker.tracks[stage]
        print(f"\n== {stage} ({track.label}) ==")

    def stage_done(self, stage: str) -> None:
        super().stage_done(stage)
        usd, eur, _ = self.tracker.cost_display()
        print(f"Kosten bisher: {usd:.2f} $ ({eur:.2f} €)")

    def substep(self, stage: str, key: str, label: str) -> None:
        super().substep(stage, key, label)
        print(f"{label} ...")

    def log(self, message: str, kind: str = "info") -> None:
        super().log(message, kind=kind)
        print(message)


class LiveUI(ProductionUI):
    def __init__(self, tracker: ProductionTracker) -> None:
        super().__init__(tracker)
        self.app = StudioApp(tracker)
        self.refresh_pending = False
        self.task: asyncio.Task | None = None

    async def __aenter__(self) -> "LiveUI":
        self.app.owner = asyncio.current_task()
        self.task = asyncio.create_task(self.app.run_async(mouse=False))
        self.task.add_done_callback(lambda task: self.app.started.set())
        await self.app.started.wait()
        if self.task.done():
            await self.task
            raise RuntimeError("Terminal konnte nicht gestartet werden")
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.app.exit()
        if self.task is not None:
            await self.task
        if exc_type is asyncio.CancelledError and self.app.owner is None:
            raise SystemExit("Abgebrochen. Der gespeicherte Fortschritt bleibt erhalten.") from None
        if exc_type is None:
            elapsed = format_clock(self.tracker.elapsed_seconds())
            _, cost, _ = self.tracker.cost_display()
            print(f"✓  {self.tracker.state.directory.name}  ·  {elapsed}  ·  {cost:.2f} €")

    def refresh(self) -> None:
        if self.app.is_running and not self.refresh_pending:
            self.refresh_pending = True
            self.app.call_after_refresh(self.draw)

    def draw(self) -> None:
        self.refresh_pending = False
        self.app.refresh_status()


class NullUI(ProductionUI):
    def __init__(self, state: EpisodeState | None = None) -> None:
        target = state if state is not None else EpisodeState(config.EPISODES_DIR / "_noop")
        super().__init__(ProductionTracker(target, talkinghead_available=False))


def _supports_live() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty() and not Console().is_dumb_terminal


def create_ui(
    state: EpisodeState,
    stop_after: str = "render",
    start_stage: str = "write",
    plain: bool = False,
) -> ProductionUI:
    tracker = ProductionTracker(state, stop_after=stop_after, start_stage=start_stage)
    if plain or not _supports_live():
        return PlainUI(tracker)
    return LiveUI(tracker)


async def run_demo(step_delay: float = 0.35) -> None:
    from xfaktor.models import Character, Direction, Line, Location, Position, Scene, SceneDirection, Screenplay, Shot, Still

    with tempfile.TemporaryDirectory() as tmp:
        state = EpisodeState(Path(tmp) / "2026-12-13-demo-xf01")
        state.set("brief", {"theme": "", "research": False, "lipsync": True})
        state.set("is_true", True)
        state.set("ingredients", [{"Ort": "Nachtapotheke"}, {"Gegenstand": "Quittung"}, {"Motiv": "Zeitsprung"}])
        tracker = ProductionTracker(state, stop_after="render", talkinghead_available=True)
        ui: ProductionUI = LiveUI(tracker) if _supports_live() else PlainUI(tracker)

        async with ui:
            ui.stage_start("write")
            for key in tracker.write_steps():
                label = WRITE_STEPS[key][0]
                ui.substep("write", key, label)
                tracker.stream_progress("Anfrage angenommen", 0)
                await asyncio.sleep(step_delay)
                tracker.stream_progress("Antwort", 528)
                ui.refresh()
                await asyncio.sleep(step_delay)
                state.set(key, {"ok": True})
                state.add_cost("write", key, 0.16)
                ui.item_done("write", key)

            characters = [
                Character(id="mara", name="Mara", role="Apothekerin", age=41, gender="female", appearance="a", wardrobe="w", voice="v"),
                Character(id="henning", name="Henning", role="Kunde", age=58, gender="male", appearance="a", wardrobe="w", voice="v"),
            ]
            locations = [
                Location(id="apotheke", name="Nachtapotheke", look="l"),
                Location(id="lager", name="Hinterzimmer", look="l"),
            ]
            scenes = [
                Scene(kind="narration", location="apotheke", time="night", characters=["mara"], action="a", lines=[Line(speaker="mara", text="t")]),
                Scene(kind="dialogue", location="apotheke", time="night", characters=["mara", "henning"], action="a", lines=[Line(speaker="henning", text="t"), Line(speaker="mara", text="t")]),
                Scene(kind="narration", location="lager", time="night", characters=["mara"], action="a", lines=[Line(speaker="mara", text="t")]),
                Scene(kind="narration", location="apotheke", time="night", characters=["mara"], action="a", lines=[Line(speaker="mara", text="t")]),
            ]
            episode = Screenplay(
                title="Der Notdienst von gestern",
                logline="Eine Apothekerin gibt nachts ein Medikament gegen ein Rezept aus, das erst am nächsten Morgen ausgestellt wird.",
                is_true=True,
                characters=characters,
                locations=locations,
                scenes=scenes,
            )
            state.set("screenplay", episode.model_dump())
            ui.log("Drehbuch fertig · 4 Szenen", kind="milestone")
            ui.stage_done("write")

            ui.stage_start("design")
            ui.stage_start("voices")
            for char in characters:
                ui.worker_start(f"v:{char.id}", "voices", "Figurenstimme", "ElevenLabs Voice Design", pool="voice")
            ui.worker_start("img:sheet:mara", "design", "Figurenbild", "Generiere 1K", pool="image")
            ui.worker_start("img:plate:apotheke", "design", "Ortsbild", "Generiere 1K", pool="image")
            await asyncio.sleep(step_delay * 2)
            for char in characters:
                ui.worker_done(f"v:{char.id}")
                state.set_artifact(f"voice:{char.id}", {"voice_id": char.id})
                ui.item_done("voices", f"voice:{char.id}")
            ui.log("Zwei Stimmen angelegt", kind="done")
            ui.stage_done("voices")

            ui.stage_start("record")
            for s, sc in enumerate(scenes):
                for n in range(len(sc.lines)):
                    key = f"line:{s}:{n}"
                    ui.worker_start(key, "record", f"Szene {s + 1} Zeile {n + 1}", "Eleven v4", pool="voice")
                    await asyncio.sleep(step_delay * 0.7)
                    ui.worker_done(key)
                    state.add_cost("record", key, 0.03)
                    state.set_artifact(key, {"path": f"audio/{s}-{n}.mp3", "duration": 6.2})
                    ui.item_done("record", key)
            ui.log("Gesprochene Zeit: 0.5 min", kind="milestone")
            ui.stage_done("record")

            for key in ("sheet:mara", "sheet:henning", "plate:apotheke", "plate:lager"):
                ui.worker_done(f"img:{key}")
                state.add_cost("images", key, 0.04)
                state.set_artifact(key, {"path": f"images/{key}.jpg", "attempts": 1, "issue": ""})
                ui.item_done("design", key)
            ui.stage_done("design")

            ui.stage_start("direct")
            ui.worker_start("direct:plan", "direct", "Regieplan", "Sonnet 5.5 · Versuch 1/3", pool="llm")
            await asyncio.sleep(step_delay * 2)
            ui.worker_done("direct:plan")
            shot = Shot(visible_characters=[], keyframe="k", motion="m", ambience="a")
            direction = Direction(
                scenes=[
                    SceneDirection(staging=[], shots=[shot, shot], stills=[]),
                    SceneDirection(
                        staging=[Position(character="mara", side="left", placement="p"), Position(character="henning", side="right", placement="p")],
                        shots=[shot],
                        stills=[Still(speaker="mara", framing="f"), Still(speaker="henning", framing="f")],
                    ),
                    SceneDirection(staging=[], shots=[shot, shot], stills=[]),
                    SceneDirection(staging=[], shots=[shot, shot], stills=[]),
                ]
            )
            state.add_cost("direct", "direction:0", 0.08)
            state.set("shot_plan", {"0": [5, 5], "1": [4], "2": [5, 5], "3": [6, 6]})
            state.set("direction", direction.model_dump())
            ui.log("Regieplan steht: 7 Einstellungen (36s Video)", kind="milestone")
            ui.stage_done("direct")

            ui.stage_start("frames")
            frame_keys = [
                "keyframe:0:0", "keyframe:0:1", "keyframe:1:0", "still:1:mara", "still:1:henning",
                "keyframe:2:0", "keyframe:2:1", "keyframe:3:0", "keyframe:3:1",
            ]
            for n, key in enumerate(frame_keys):
                ui.worker_start(f"img:{key}", "frames", "Szenenbild", "Generieren und prüfen", pool="image")
                await asyncio.sleep(step_delay * 0.7)
                ui.worker_done(f"img:{key}")
                state.add_cost("images", key, 0.05)
                state.set_artifact(key, {"path": f"images/{key}.jpg", "attempts": 1, "issue": ""})
                ui.item_done("frames", key)
                if key == "still:1:henning":
                    ui.stage_start("lipsync")
                    ui.worker_start("ls:0", "lipsync", "Lip-Sync Szene 2 Zeile 1", "talkinghead", pool="lipsync")
            ui.stage_done("frames")

            ui.stage_start("film")
            ui.log("Kostenprognose inklusive Videos: 2.38 €", kind="milestone")
            shots = [(0, 0), (0, 1), (1, 0), (2, 0), (2, 1), (3, 0), (3, 1)]
            for s, n in shots:
                state.set_artifact(f"video:{s}:{n}", {"job_id": f"job-{s}-{n}"})
            ui.sync()
            await asyncio.sleep(step_delay * 1.5)
            ui.worker_done("ls:0")
            ui.item_done("lipsync", "lipsync:1:0")
            ui.worker_start("ls:1", "lipsync", "Lip-Sync Szene 2 Zeile 2", "talkinghead", pool="lipsync")
            for s, n in shots:
                key = f"video:{s}:{n}"
                ui.worker_start(f"v:{key}", "film", f"Szene {s + 1} Shot {n + 1}", "Dreht in Cloud", pool="cloud_video")
                await asyncio.sleep(step_delay * 0.5)
                ui.worker_done(f"v:{key}")
                state.add_cost("film", key, 0.11)
                state.set_artifact(key, {"job_id": f"job-{s}-{n}", "path": f"video/{s}-{n}.mp4"})
                ui.item_done("film", key)
            ui.stage_done("film")

            ui.worker_done("ls:1")
            ui.item_done("lipsync", "lipsync:1:1")
            ui.stage_done("lipsync")

            ui.stage_start("render")
            for n in range(len(scenes)):
                ui.worker_start(f"r:{n}", "render", f"Szene {n + 1}/{len(scenes)}", "ffmpeg", pool="render")
                await asyncio.sleep(step_delay * 0.8)
                ui.worker_done(f"r:{n}")
                ui.scene_rendered(n)
                ui.log(f"Szene {n + 1}/{len(scenes)} gerendert", kind="done")
            ui.substep("render", "final_mix", "1080p-Endmischung")
            ui.worker_start("render:mix", "render", "1080p-Endmischung", "Musik-Ducking, Filmkorn & -16 LUFS", pool="render")
            await asyncio.sleep(step_delay * 1.5)
            ui.worker_done("render:mix")
            ui.mark_final_mix_done()
            ui.mark_voices_cleaned()
            state.set("output", "der-notdienst-von-gestern.mp4")
            ui.log("Fertige Folge gespeichert", kind="milestone")
            ui.stage_done("render")
            ui.finish()
