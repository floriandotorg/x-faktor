import asyncio
from contextlib import suppress
from datetime import datetime, timedelta
from io import StringIO
import math
from pathlib import Path
import sys
import tempfile
import time

from rich.console import Console, ConsoleOptions, RenderResult
from rich.live import Live
from rich.screen import Screen
from rich.segment import Segment
from rich.style import Style
from rich.text import Text

from xfaktor import config
from xfaktor.progress import (
    WRITE_STEP_LABELS,
    ProductionTracker,
    SceneCell,
    TrackState,
    format_clock,
)
from xfaktor.state import EpisodeState

GOLD = "#f0b429"
CYAN = "#5cc8e6"
EMERALD = "#3ccf91"
CRIMSON = "#ef5350"
TEXT_PRIMARY = "#e6edf3"
TEXT_MUTED = "#7d8590"
BORDER = "#3d444d"
TRACK_EMPTY = "#2a3038"

BLOCKS = " ▏▎▍▌▋▊▉█"


def clip_text(value: str, limit: int) -> str:
    if limit <= 0:
        return ""
    clean = " ".join(value.split())
    if len(clean) <= limit:
        return clean
    if limit <= 3:
        return clean[:limit]
    return clean[: limit - 3] + "..."


def pad_right(text: Text, width: int) -> Text:
    current = text.cell_len
    if current > width:
        cropped = text.copy()
        cropped.truncate(width)
        return cropped
    if current < width:
        padded = text.copy()
        padded.append(" " * (width - current))
        return padded
    return text


def smooth_bar(fraction: float, width: int, color: str = GOLD) -> Text:
    width = max(4, width)
    clamped = min(1.0, max(0.0, fraction))
    fill_color = EMERALD if clamped >= 0.999 else color
    eighths = round(clamped * width * 8)
    full_cells, remainder = divmod(eighths, 8)
    bar = Text()
    for n in range(width):
        if n < full_cells:
            bar.append("█", style=fill_color)
        elif n == full_cells and remainder > 0:
            bar.append(BLOCKS[remainder], style=f"{fill_color} on {TRACK_EMPTY}")
        else:
            bar.append("░", style=TRACK_EMPTY)
    return bar


def scene_bar(done: int, total: int, width: int, active: int = 0) -> Text:
    bar = Text()
    if total <= 0:
        bar.append("─" * width, style=TRACK_EMPTY)
        return bar
    done_cells = round((min(done, total) / total) * width)
    active_cells = min(width - done_cells, math.ceil((active / total) * width)) if active > 0 else 0
    if done > 0 and done < total and done_cells == 0:
        done_cells = 1
    if done > 0 and done < total and done_cells == width:
        done_cells = width - 1
    fill_style = EMERALD if done >= total else GOLD
    for n in range(width):
        if n < done_cells:
            bar.append("━", style=fill_style)
        elif n < done_cells + active_cells:
            bar.append("━", style=CYAN)
        else:
            bar.append("─", style=TRACK_EMPTY)
    return bar


class StudioDashboard:
    def __init__(self, tracker: ProductionTracker) -> None:
        self.tracker = tracker

    def _frame_border_style(self) -> str:
        if self.tracker.failed_message:
            return CRIMSON
        if self.tracker.finished_at is not None:
            return EMERALD
        return BORDER

    def _top_border(self, width: int) -> Text:
        bstyle = self._frame_border_style()
        episode_id = f" Folge {self.tracker.state.directory.name} "
        left_title = " X-FAKTOR "
        inner = max(4, width - 2)
        dashes = max(1, inner - len(left_title) - len(episode_id) - 2)
        line = Text()
        line.append("╭─", style=bstyle)
        line.append(left_title, style=f"bold {GOLD}")
        line.append("─" * dashes, style=bstyle)
        if len(left_title) + len(episode_id) + 3 <= inner:
            line.append(episode_id, style=TEXT_MUTED)
            line.append("─", style=bstyle)
        else:
            line.append("─" * max(0, inner - 1 - len(left_title) - dashes), style=bstyle)
        line.append("╮", style=bstyle)
        return pad_right(line, width)

    def _bottom_border(self, width: int) -> Text:
        bstyle = self._frame_border_style()
        line = Text()
        line.append("╰", style=bstyle)
        line.append("─" * max(1, width - 2), style=bstyle)
        line.append("╯", style=bstyle)
        return line

    def _divider(
        self,
        width: int,
        left_label: str,
        split_col: int | None = None,
        right_label: str = "",
        join_top: bool = False,
        join_bottom: bool = False,
    ) -> Text:
        bstyle = self._frame_border_style()
        inner = max(4, width - 2)
        line = Text()
        line.append("├", style=bstyle)

        if split_col is not None and not join_bottom:
            left_span = split_col
            right_span = max(1, inner - left_span - 1)
            ltag = f" {left_label} "
            rtag = f" {right_label} "
            line.append("─", style=bstyle)
            line.append(ltag[: max(0, left_span - 1)], style=f"bold {TEXT_PRIMARY}")
            line.append("─" * max(0, left_span - 1 - len(ltag)), style=bstyle)
            line.append("┼" if join_top else "┬", style=bstyle)
            line.append("─", style=bstyle)
            line.append(rtag[: max(0, right_span - 1)], style=f"bold {TEXT_PRIMARY}")
            line.append("─" * max(0, right_span - 1 - len(rtag)), style=bstyle)
        elif split_col is not None and join_bottom:
            left_span = split_col
            right_span = max(1, inner - left_span - 1)
            ltag = f" {left_label} "
            line.append("─", style=bstyle)
            line.append(ltag[: max(0, left_span - 1)], style=f"bold {TEXT_PRIMARY}")
            line.append("─" * max(0, left_span - 1 - len(ltag)), style=bstyle)
            line.append("┴", style=bstyle)
            line.append("─" * right_span, style=bstyle)
        else:
            tag = f" {left_label} "
            line.append("─", style=bstyle)
            line.append(tag[: max(0, inner - 1)], style=f"bold {TEXT_PRIMARY}")
            line.append("─" * max(0, inner - 1 - len(tag)), style=bstyle)

        line.append("┤", style=bstyle)
        return pad_right(line, width)

    def _boxed_row(self, width: int, content: Text) -> Text:
        bstyle = self._frame_border_style()
        inner = max(2, width - 2)
        row = Text()
        row.append("│", style=bstyle)
        row.append_text(pad_right(content, inner))
        row.append("│", style=bstyle)
        return row

    def _split_row(self, width: int, left_span: int, left: Text, right: Text) -> Text:
        bstyle = self._frame_border_style()
        inner = max(4, width - 2)
        right_span = max(1, inner - left_span - 1)
        row = Text()
        row.append("│", style=bstyle)
        row.append_text(pad_right(left, left_span))
        row.append("│", style=bstyle)
        row.append_text(pad_right(right, right_span))
        row.append("│", style=bstyle)
        return row

    def _header_rows(self, width: int, compact: bool) -> list[Text]:
        inner = max(20, width - 2)
        title, logline = self.tracker.episode_headline()
        elapsed = format_clock(self.tracker.elapsed_seconds())
        eta_sec = self.tracker.display_eta_seconds()

        if self.tracker.finished_at is not None:
            eta_val = "fertig"
            end_val = "--:--"
        elif self.tracker.failed_message:
            eta_val = "Stopp"
            end_val = "--:--"
        else:
            eta_val = f"~{format_clock(eta_sec)}"
            finish_clock = (datetime.now() + timedelta(seconds=eta_sec)).strftime("%H:%M")
            end_val = f"~{finish_clock}"

        _, eur, projected_eur = self.tracker.cost_display()
        cost_val = f"{eur:.2f} €"
        proj_val = f"~{projected_eur:.2f} €" if projected_eur is not None else "offen"

        hud_w = 39 if inner >= 74 else 0
        left_w = max(16, inner - hud_w - 3)

        row1 = Text("  ")
        row1.append_text(pad_right(Text(clip_text(title, left_w), style=f"bold {TEXT_PRIMARY}"), left_w))
        if hud_w > 0:
            hud1 = Text("  Laufzeit ", style=TEXT_MUTED)
            hud1.append(f"{elapsed:>8}", style=TEXT_PRIMARY)
            hud1.append("   Kosten   ", style=TEXT_MUTED)
            hud1.append(f"{cost_val:>8}", style=TEXT_PRIMARY)
            row1.append_text(pad_right(hud1, hud_w))

        progress = self.tracker.overall_progress()
        stage_idx, stage_total, _ = self.tracker.stage_position()
        right_tag = f"  {progress * 100:5.1f}%  ·  Stufe {stage_idx}/{stage_total}  "
        left_tag = "  Gesamt    "
        bar_w = max(8, inner - len(left_tag) - len(right_tag))
        bar_row = Text(left_tag, style=TEXT_MUTED)
        bar_row.append_text(smooth_bar(progress, bar_w))
        bar_row.append(right_tag, style=TEXT_PRIMARY)

        if compact:
            return [
                self._boxed_row(width, row1),
                self._boxed_row(width, Text("")),
                self._boxed_row(width, bar_row),
            ]

        row2 = Text("  ")
        row2.append_text(pad_right(Text(clip_text(logline, left_w), style=TEXT_MUTED), left_w))
        if hud_w > 0:
            hud2 = Text("  Restzeit ", style=TEXT_MUTED)
            eta_style = EMERALD if self.tracker.finished_at is not None else GOLD
            hud2.append(f"{eta_val:>8}", style=f"bold {eta_style}")
            hud2.append("   Prognose ", style=TEXT_MUTED)
            hud2.append(f"{proj_val:>8}", style=CYAN if projected_eur is not None else TEXT_MUTED)
            row2.append_text(pad_right(hud2, hud_w))

        meta = Text()
        is_true = self.tracker.state.get("is_true")
        parts: list[tuple[str, str]] = []
        if is_true is not None:
            parts.append(("Auflösung: Wahr", EMERALD) if is_true else ("Auflösung: Falsch", CRIMSON))
        for badge in self.tracker.episode_badges()[1:]:
            if not badge.startswith("Auflösung"):
                parts.append((badge, TEXT_MUTED))
        if not parts:
            parts.append(("Vorbereitung läuft", TEXT_MUTED))
        for n, (piece, color) in enumerate(parts):
            if n > 0:
                meta.append(" · ", style=BORDER)
            meta.append(piece, style=color)

        row3 = Text("  ")
        row3.append_text(pad_right(meta, left_w))
        if hud_w > 0:
            hud3 = Text("  Ende ca. ", style=TEXT_MUTED)
            hud3.append(f"{end_val:>8}", style=TEXT_PRIMARY)
            row3.append_text(pad_right(hud3, hud_w))

        return [
            self._boxed_row(width, row1),
            self._boxed_row(width, row2),
            self._boxed_row(width, row3),
            self._boxed_row(width, Text("")),
            self._boxed_row(width, bar_row),
        ]

    def _track_counter(self, track: TrackState) -> str:
        if track.status == "paused":
            return "Halt"
        if not track.enabled:
            return "aus"
        if track.name == "write":
            return "fertig" if track.status == "done" else f"{track.done} / {track.total}"
        if track.name == "direct":
            if track.status == "done" and track.total > 0:
                return f"{track.total} Sz."
            return "fertig" if track.status == "done" else "offen"
        if track.name == "render" and track.status == "pending" and track.done == 0:
            return "offen"
        if track.total > 0:
            return f"{track.done} / {track.total}"
        if track.status == "done":
            return "fertig"
        return "offen"

    def _track_duration(self, track: TrackState) -> tuple[str, str]:
        now = self.tracker.clock()
        if track.status == "paused" or not track.enabled:
            return "--:--", TRACK_EMPTY
        if track.status in ("active", "done", "failed") and track.started_at is not None:
            color = EMERALD if track.status == "done" else (CRIMSON if track.status == "failed" else GOLD)
            return format_clock(track.elapsed(now)), color
        if track.status == "done":
            return "Cache", TEXT_MUTED
        est = self.tracker.stage_remaining_seconds(track.name)
        if est > 0:
            return f"~{format_clock(est)}", TEXT_MUTED
        return "--:--", TRACK_EMPTY

    def _ablauf_lines(self, col_width: int) -> list[Text]:
        next_stage = self.tracker.next_foreground_stage()
        order = ["write", "voices", "record", "direct", "design", "frames", "lipsync", "film", "render"]
        rows: list[Text] = [Text("")]
        step_num = 0

        name_w = max(12, col_width - 24)
        for name in order:
            track = self.tracker.tracks[name]
            is_sub = name == "lipsync"
            if not is_sub:
                step_num += 1

            is_fg = name == self.tracker.current_stage and track.status == "active"
            row = Text("  ")
            if not track.enabled:
                row.append("·  ", style=TRACK_EMPTY)
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                row.append_text(pad_right(Text(f"{prefix}{track.label}", style=TRACK_EMPTY), name_w))
            elif track.status == "done":
                row.append("✓  ", style=EMERALD)
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                row.append_text(pad_right(Text(f"{prefix}{track.label}", style=TEXT_MUTED), name_w))
            elif track.status == "failed":
                row.append("✗  ", style=f"bold {CRIMSON}")
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                row.append_text(pad_right(Text(f"{prefix}{track.label}", style=f"bold {CRIMSON}"), name_w))
            elif is_fg:
                row.append("●  ", style=f"bold {GOLD}")
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                row.append_text(pad_right(Text(f"{prefix}{track.label}", style=f"bold {TEXT_PRIMARY}"), name_w))
            elif track.status == "active" and track.parallel:
                row.append("◐  ", style=CYAN)
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                label_txt = f"{prefix}{track.label}"
                row.append_text(pad_right(Text(label_txt, style=CYAN), name_w))
            elif name == next_stage:
                row.append("→  ", style=CYAN)
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                row.append_text(pad_right(Text(f"{prefix}{track.label}", style=TEXT_PRIMARY), name_w))
            else:
                row.append("○  ", style=TEXT_MUTED)
                prefix = "   ↳ " if is_sub else f"{step_num}  "
                row.append_text(pad_right(Text(f"{prefix}{track.label}", style=TEXT_MUTED), name_w))

            count_str = self._track_counter(track)
            count_style = TEXT_PRIMARY if is_fg else (CYAN if track.status == "active" else TEXT_MUTED)
            if not track.enabled or track.status == "paused":
                count_style = TRACK_EMPTY
            row.append(f"{count_str:>9}  ", style=count_style)

            dur_str, dur_style = self._track_duration(track)
            row.append(f"{dur_str:>6}", style=dur_style)
            rows.append(pad_right(row, col_width))

        rows.append(Text(""))
        return rows

    def _aktuell_lines(self, col_width: int) -> list[Text]:
        current = self.tracker.tracks[self.tracker.current_stage]
        fraction = self.tracker._track_smooth_fraction(current.name)
        rows: list[Text] = [Text("")]

        head = Text("  ")
        if self.tracker.finished_at is not None:
            head.append("✓ ", style=f"bold {EMERALD}")
            head.append("Produktion abgeschlossen", style=f"bold {TEXT_PRIMARY}")
        elif self.tracker.failed_message:
            head.append("✗ ", style=f"bold {CRIMSON}")
            head.append(clip_text(self.tracker.failed_message, max(16, col_width - 6)), style=f"bold {CRIMSON}")
        else:
            head.append("● ", style=f"bold {GOLD}")
            detail = current.substep_label if current.substep_label else current.subtitle
            head.append(
                clip_text(f"{current.label} · {detail}", max(18, col_width - 6)),
                style=f"bold {TEXT_PRIMARY}",
            )
        rows.append(pad_right(head, col_width))

        counter = self._track_counter(current)
        right_label = f"  {counter:>9}  "
        bar_w = max(8, col_width - 4 - len(right_label))
        bar_line = Text("    ")
        bar_line.append_text(smooth_bar(fraction, bar_w, color=GOLD))
        bar_line.append(right_label, style=TEXT_PRIMARY)
        rows.append(pad_right(bar_line, col_width))

        rows.append(Text(""))

        lanes, extra = self.tracker.worker_lanes(4)
        all_empty = all(slot is None for slot in lanes)
        label_w = max(14, (col_width - 14) // 2)
        detail_w = max(10, col_width - 14 - label_w)

        for n in range(4):
            slot = lanes[n]
            if slot is not None:
                wline = Text("    ")
                bullet_color = CYAN if slot.pool == "lipsync" else GOLD
                wline.append("▸ ", style=bullet_color)
                wline.append_text(pad_right(Text(clip_text(slot.label, label_w), style=TEXT_PRIMARY), label_w))
                wline.append("  ")
                wline.append_text(pad_right(Text(clip_text(slot.detail, detail_w), style=TEXT_MUTED), detail_w))
                wline.append(f"{int(slot.elapsed):>4}s", style=TEXT_MUTED)
                rows.append(pad_right(wline, col_width))
            elif n == 0 and all_empty:
                idle_msg = (
                    "    Alle Schritte fertig."
                    if self.tracker.finished_at is not None
                    else f"    Modell aktiv: {current.model}"
                )
                rows.append(pad_right(Text(clip_text(idle_msg, col_width - 2), style=TEXT_MUTED), col_width))
            else:
                rows.append(Text(""))

        if extra > 0:
            noun = "Aufgabe" if extra == 1 else "Aufgaben"
            extra_txt = Text(f"      + {extra} weitere {noun} parallel aktiv", style=TEXT_MUTED)
            rows.append(pad_right(extra_txt, col_width))
        else:
            rows.append(Text(""))

        next_items = self.tracker.whats_next()
        first_next = next_items[0] if len(next_items) > 0 else ""
        second_next = next_items[1] if len(next_items) > 1 else ""

        n1 = Text("  Als Nächstes   ", style=TEXT_MUTED)
        if first_next:
            n1.append("→ ", style=CYAN)
            n1.append(clip_text(first_next, max(12, col_width - 21)), style=TEXT_PRIMARY)
        rows.append(pad_right(n1, col_width))

        n2 = Text("                 ")
        if second_next:
            n2.append("→ ", style=TEXT_MUTED)
            n2.append(clip_text(second_next, max(12, col_width - 21)), style=TEXT_MUTED)
        rows.append(pad_right(n2, col_width))

        return rows

    def _autorenraum_rows(self, width: int) -> list[Text]:
        inner = max(20, width - 2)
        steps = self.tracker.write_steps()
        active_sub = self.tracker.tracks["write"].substep_key

        chain = Text("  ")
        for n, key in enumerate(steps):
            if n > 0:
                chain.append("   ───   ", style=BORDER)
            label = WRITE_STEP_LABELS.get(key, key)
            if self.tracker.state.get(key) is not None:
                chain.append(f"✓ {label}", style=EMERALD)
            elif key == active_sub:
                chain.append(f"● {label}", style=f"bold {GOLD}")
            else:
                chain.append(f"○ {label}", style=TEXT_MUTED)

        brief = self.tracker.state.get("brief") or {}
        ingredients = self.tracker.state.get("ingredients")
        source_line = Text("  Grundlage   ", style=TEXT_MUTED)
        if brief.get("theme"):
            source_line.append(clip_text(str(brief["theme"]), max(16, inner - 16)), style=TEXT_PRIMARY)
        elif ingredients:
            flat = [
                ", ".join(f"{k}: {v}" for k, v in entry.items()) if isinstance(entry, dict) else str(entry)
                for entry in ingredients[:3]
            ]
            source_line.append(clip_text("  ·  ".join(flat), max(16, inner - 16)), style=TEXT_PRIMARY)
        else:
            source_line.append("Zutaten werden gezogen ...", style=TEXT_MUTED)

        choice_line = Text("  Auswahl     ", style=TEXT_MUTED)
        title, logline = self.tracker.episode_headline()
        if title.startswith("„"):
            choice_line.append(clip_text(f"{title} · {logline}", max(16, inner - 16)), style=TEXT_PRIMARY)
        else:
            choice_line.append("Steht nach der Ideenauswahl fest", style=TEXT_MUTED)

        return [
            self._boxed_row(width, chain),
            self._boxed_row(width, Text("")),
            self._boxed_row(width, source_line),
            self._boxed_row(width, choice_line),
            self._boxed_row(width, Text("")),
        ]

    def _szenen_rows(self, width: int, cells: list[SceneCell]) -> list[Text]:
        inner = max(24, width - 2)
        label_col = 12
        avail = max(12, inner - label_col - 2)
        max_cols = max(1, min(len(cells), avail // 9))
        shown = cells[:max_cols]
        col_w = max(9, min(14, avail // max(len(shown), 1)))
        bar_w = max(5, col_w - 3)

        header = Text("  ")
        header.append_text(pad_right(Text("", style=TEXT_MUTED), label_col - 2))
        for cell in shown:
            tag = "Erz." if cell.kind == "narration" else "Dial."
            col_head = Text(f"S{cell.number:02d} ", style=TEXT_PRIMARY)
            col_head.append(tag, style=CYAN if cell.kind == "dialogue" else TEXT_MUTED)
            header.append_text(pad_right(col_head, col_w))
        if len(cells) > max_cols:
            header.append(f"+{len(cells) - max_cols}", style=TEXT_MUTED)

        def build_track_row(title: str, picker) -> Text:
            line = Text("  ")
            line.append_text(pad_right(Text(title, style=TEXT_MUTED), label_col - 2))
            for cell in shown:
                done, total, active = picker(cell)
                seg = scene_bar(done, total, bar_w, active=active)
                line.append_text(pad_right(seg, col_w))
            return line

        ton_row = build_track_row("Ton", lambda c: (c.audio_done, c.audio_total, 0))
        bild_row = build_track_row("Bild", lambda c: (c.frames_done, c.frames_total, 0))
        film_row = build_track_row(
            "Video",
            lambda c: (
                c.video_done + c.lipsync_done,
                c.video_total + c.lipsync_total,
                c.video_active,
            ),
        )
        cut_row = build_track_row("Schnitt", lambda c: (1 if c.rendered else 0, 1, 0))

        return [
            self._boxed_row(width, header),
            self._boxed_row(width, ton_row),
            self._boxed_row(width, bild_row),
            self._boxed_row(width, film_row),
            self._boxed_row(width, cut_row),
        ]

    def _protokoll_rows(self, width: int, row_count: int = 4) -> list[Text]:
        inner = max(20, width - 2)
        entries = list(self.tracker.logs)[-row_count:]
        style_map = {
            "done": ("✓", EMERALD),
            "milestone": ("★", GOLD),
            "retry": ("↻", GOLD),
            "warn": ("!", CRIMSON),
            "info": ("·", TEXT_MUTED),
        }
        rows: list[Text] = []
        for n in range(row_count):
            if n < len(entries):
                entry = entries[n]
                icon, color = style_map.get(entry.kind, ("·", TEXT_MUTED))
                line = Text(f"  {entry.timestamp}  ", style=TEXT_MUTED)
                line.append(f"{icon}  ", style=color)
                msg_style = TEXT_PRIMARY if entry.kind in ("milestone", "warn", "retry") else TEXT_MUTED
                line.append(clip_text(entry.message, max(12, inner - 16)), style=msg_style)
                rows.append(self._boxed_row(width, line))
            elif n == 0 and not entries:
                rows.append(self._boxed_row(width, Text("  Bereit · warte auf erste Ergebnisse ...", style=TEXT_MUTED)))
            else:
                rows.append(self._boxed_row(width, Text("")))
        return rows

    def _build_lines(self, width: int, height: int) -> list[Text]:
        width = max(56, width)
        two_cols = width >= 92
        left_span = 45 if width >= 104 else 42

        compact_header = height < 25
        show_lower = height >= 25
        show_log = height >= 31

        lines: list[Text] = [self._top_border(width)]
        lines.extend(self._header_rows(width, compact=compact_header))

        if two_cols:
            lines.append(self._divider(width, "Ablauf", split_col=left_span, right_label="Aktuell"))
            right_span = max(20, width - 2 - left_span - 1)
            left_rows = self._ablauf_lines(left_span)
            right_rows = self._aktuell_lines(right_span)
            for n in range(len(left_rows)):
                lines.append(self._split_row(width, left_span, left_rows[n], right_rows[n]))
        else:
            lines.append(self._divider(width, "Aktuell"))
            for row in self._aktuell_lines(width - 2):
                lines.append(self._boxed_row(width, row))

        if show_lower:
            cells = self.tracker.scene_cells()
            lower_title = "Szenen" if cells else "Autorenraum"
            lines.append(
                self._divider(
                    width,
                    lower_title,
                    split_col=left_span if two_cols else None,
                    join_bottom=two_cols,
                )
            )
            if cells:
                lines.extend(self._szenen_rows(width, cells))
            else:
                lines.extend(self._autorenraum_rows(width))

        if show_log:
            lines.append(
                self._divider(
                    width,
                    "Protokoll",
                    split_col=left_span if (two_cols and not show_lower) else None,
                    join_bottom=(two_cols and not show_lower),
                )
            )
            lines.extend(self._protokoll_rows(width, row_count=4))

        lines.append(self._bottom_border(width))
        if len(lines) > height:
            return lines[:height]
        return lines

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        width = options.max_width or console.size.width or 110
        height = options.max_height or console.size.height or 34
        rows = self._build_lines(width, max(1, height))
        render_opts = options.update_width(width)
        for n, row in enumerate(rows):
            row.no_wrap = True
            row.end = ""
            yield from console.render(row, render_opts)
            if n + 1 < len(rows):
                yield Segment.line()


def render_text(tracker: ProductionTracker, width: int = 120, height: int = 36) -> str:
    buffer = StringIO()
    console = Console(file=buffer, width=width, height=height, force_terminal=False, color_system=None)
    console.print(StudioDashboard(tracker), end="")
    return buffer.getvalue()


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
        self.console = Console()
        self.dashboard = StudioDashboard(tracker)
        self._screen = Screen(self.dashboard, style=Style.null())
        self._live: Live | None = None
        self._ticker: asyncio.Task | None = None
        self._last_draw = 0.0

    async def _tick_loop(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            self._draw(force=True)

    def _draw(self, force: bool = False) -> None:
        if self._live is None:
            return
        now = time.monotonic()
        if not force and (now - self._last_draw) < 0.2:
            return
        self._last_draw = now
        self._live.update(self._screen, refresh=True)

    def __enter__(self) -> "LiveUI":
        self._live = Live(
            self._screen,
            console=self.console,
            screen=True,
            auto_refresh=False,
        )
        self._live.__enter__()
        self._draw(force=True)
        try:
            loop = asyncio.get_running_loop()
            self._ticker = loop.create_task(self._tick_loop())
        except RuntimeError:
            self._ticker = None
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._ticker is not None:
            self._ticker.cancel()
            self._ticker = None
        if exc_type is not None and not self.tracker.failed_message:
            label = "Abgebrochen durch Benutzer" if exc_type is KeyboardInterrupt else f"Fehler: {exc}"
            self.tracker.fail(label)
        if self._live is not None:
            self._draw(force=True)
            self._live.__exit__(exc_type, exc, tb)
            self._live = None
            self.console.print(self.dashboard)

    async def __aexit__(self, exc_type, exc, tb) -> None:
        ticker = self._ticker
        self._ticker = None
        if ticker is not None:
            ticker.cancel()
            with suppress(asyncio.CancelledError):
                await ticker
        self.__exit__(exc_type, exc, tb)

    def refresh(self) -> None:
        self._draw(force=False)


class NullUI(ProductionUI):
    def __init__(self, state: EpisodeState | None = None) -> None:
        target = state if state is not None else EpisodeState(config.EPISODES_DIR / "_noop")
        super().__init__(ProductionTracker(target, talkinghead_available=False))


def _supports_live() -> bool:
    return sys.stdout.isatty() and not Console().is_dumb_terminal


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
            demo_steps: list[tuple[str, str, float, dict]] = [
                (
                    "ideas",
                    "6 Ideen",
                    0.32,
                    {
                        "pitches": [
                            {
                                "title": "Der Notdienst von gestern",
                                "logline": "Eine Apothekerin gibt nachts ein Medikament gegen ein Rezept aus, das erst am nächsten Morgen ausgestellt wird.",
                                "rule": "Die Nachtklappe verbindet zwei aufeinanderfolgende Nächte.",
                                "story": "Mara hat Notdienst.",
                            }
                        ]
                    },
                ),
                ("choice", "Auswahl", 0.14, {"chosen": 0, "reason": "Klarer Haken", "keep_simple": "Nur zwei Figuren"}),
                ("first_draft", "Drehbuch", 0.54, {"ok": True}),
                ("listening", "Hörprobe", 0.16, {"ok": True}),
            ]
            for key, label, cost, payload in demo_steps:
                ui.substep("write", key, label)
                ui.worker_start(f"w:{key}", "write", label, "Autorenraum", pool="llm")
                await asyncio.sleep(step_delay * 2)
                ui.worker_done(f"w:{key}")
                state.set(key, payload)
                state.add_cost("write", key, cost)
                ui.item_done("write", key)
                if key == "choice":
                    ui.log("Gewählt: „Der Notdienst von gestern“", kind="milestone")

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
            ui.log("Drehbuch fertig: „Der Notdienst von gestern“ (4 Szenen)", kind="milestone")
            ui.stage_done("write")

            ui.stage_start("design")
            ui.stage_start("voices")
            for char in characters:
                ui.worker_start(f"v:{char.id}", "voices", f"Stimme: {char.name}", "ElevenLabs Voice Design", pool="voice")
            ui.worker_start("img:sheet:mara", "design", "sheet:mara", "Generiere 1K", pool="image")
            ui.worker_start("img:plate:apotheke", "design", "plate:apotheke", "Generiere 1K", pool="image")
            await asyncio.sleep(step_delay * 2)
            for char in characters:
                ui.worker_done(f"v:{char.id}")
                state.set_artifact(f"voice:{char.id}", {"voice_id": char.id})
                ui.item_done("voices", f"voice:{char.id}")
            ui.log("Stimmen für Mara und Henning angelegt", kind="done")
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
                ui.worker_start(f"img:{key}", "frames", key, "Generiere & Prüfe", pool="image")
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
            ui.log("Fertig: der-notdienst-von-gestern.mp4", kind="milestone")
            ui.stage_done("render")
            ui.finish()
