# X-Faktor

Erzeugt kurze Mystery-Folgen im Stil von „X-Faktor: Das Unfassbare“: Drehbuch, Stimmen, Bilder, B-Roll und fertiger Schnitt.

## Pipeline

| Stufe | Was passiert | Modell |
|---|---|---|
| `write` | Autorenraum: 8 Pitches aus zufälligen Zutaten, Auswahl, Entwurf, Script Doctor, Überarbeitung, Umwandlung ins Produktionsformat. Ergebnis in `drehbuch.md`, alle Zwischenschritte in `autorenraum.md` | Fable 5.2 schreibt, Opus 5.5 bewertet, Sonnet 5.5 wandelt um |
| `voices` | Eine eigene Stimme pro Figur aus ihrer Beschreibung | ElevenLabs Voice Design |
| `record` | Alle Zeilen sprechen, Längen messen | ElevenLabs Eleven v4 |
| `direct` | Shot-Liste und Bild-/Video-Prompts passend zu den Längen | Claude Sonnet 5.5 |
| `design` | Character Sheets und Ortsbilder als Referenzen | Nano Banana 3 (OpenRouter) |
| `frames` | Keyframes für B-Roll und Standbilder für Dialoge, jeweils gegen die Character Sheets geprüft | Nano Banana 3, Sonnet 5.5 |
| `film` | B-Roll mit Atmo-Ton in 360p, vorher Kostenhochrechnung | Gemini Omni 1.2 Flash (OpenRouter) |
| `render` | Schnitt in 1080p, Lip-Sync für Dialoge, Kamerafahrten, Ducking, Musik, Titel, Filmkorn, Lautheitsnorm | ffmpeg, talkinghead |

Jede Stufe speichert ihren Stand in `episodes/<id>/state.json`. Nach einem Abbruch macht `uv run xfaktor` dort weiter, ohne Fertiges erneut zu bezahlen.

## Setup

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und ffmpeg.

```sh
uv sync
```

In `.env`:

```
ANTHROPIC_API_KEY=
OPENROUTER_API_KEY=
ELEVENLABS_API_KEY=
```

In `assets/` werden `background.mp3`, `true.mp4`/`true.mp3` und `false.mp4`/`false.mp3` erwartet.

Für Lippenbewegungen in Dialogen (kostenlos, läuft lokal auf Apple Silicon, ca. 0,5 s Rechenzeit pro Frame):

```sh
uv tool install --python 3.11 "git+https://github.com/Ampixa/talkinghead.git@887c7fc0581cd58ec68ab5f3951722befa861109"
```

Ohne talkinghead bekommen Dialoge automatisch nur Kamerafahrten.

Prüfen, ob alle Zugänge funktionieren (kostet wenige Cent):

```sh
uv run xfaktor selftest
```

## Benutzung

```sh
uv run xfaktor
```

Das ist alles: Gibt es eine unfertige Folge, wird sie fortgesetzt, sonst beginnt eine neue. Bricht etwas ab, einfach denselben Befehl erneut aufrufen. Fertige Teile werden nicht noch einmal bezahlt, einzelne API-Fehler werden vorher schon automatisch bis zu dreimal wiederholt.

```sh
uv run xfaktor "Ein Leuchtturmwärter hört nachts Funksprüche eines Schiffs, das 1953 gesunken ist"
uv run xfaktor ideen/leuchtturm.txt
uv run xfaktor --research --stop-after write
uv run xfaktor --stop-after write
uv run xfaktor new
uv run xfaktor status
uv run xfaktor list
uv run xfaktor redo <id> still:5: video:3:
uv run xfaktor render <id>
uv run xfaktor cleanup-voices <id>
```

- Die Länge (3 bis 4 Minuten) ergibt sich aus dem Drehbuch.
- `--research` baut wahre Folgen auf echten Fällen auf, die per Websuche gefunden werden. Ob eine Folge am Ende als wahr oder falsch aufgelöst wird, entscheidet der Zufall vorab. Die Zutaten für die Pitches stehen in `src/xfaktor/ingredients.py`, die verbotenen Klischees in `src/xfaktor/prompts.py` (`CLICHES`). Beide Listen sollen mit der Zeit wachsen.
- Ein Text hinter dem Befehl gibt Thema, Idee oder Vorgaben vor, auch als Pfad zu einer Textdatei. Mit Text startet immer eine neue Folge, ohne Text wird eine unfertige fortgesetzt.
- `--stop-after write` hält nach dem Drehbuch (`episodes/<id>/drehbuch.md`) an. Der nächste Aufruf von `uv run xfaktor` macht weiter.
- Vor den Videos werden die Gesamtkosten hochgerechnet und angezeigt.
- `new` startet eine neue Folge, auch wenn noch eine unfertige existiert.
- Dialogbilder bekommen Lippenbewegungen (talkinghead, lokal, kostenlos). `--no-lipsync` schaltet das für eine neue Folge ab. Klappt es bei einem Bild nicht, etwa weil kein Gesicht erkannt wird, bleibt es dort bei der Kamerafahrt. Fertige Lip-Sync-Clips werden in `episodes/<id>/lipsync/` zwischengespeichert, ein neuer Schnitt rechnet sie nicht noch einmal.
- `redo` verwirft Teile (Präfixe wie `still:5:`, `video:3:` oder `direction`), danach erzeugt `uv run xfaktor --episode <id>` sie neu.
- Voice Design legt pro Folge neue Stimmen bei ElevenLabs an. `cleanup-voices` löscht sie, wenn die Folge fertig ist, damit die Stimmplätze nicht volllaufen.

## Archiv

`archive/` enthält alle Folgen der alten Version (Videos, Episoden-JSONs, Einzelszenen und die Rohdateien in `archive/content/`) sowie Testläufe. Es ist nicht in Git und darf nicht gelöscht werden.

## Tests

```sh
uv run pytest
```
