# X-Faktor

Erzeugt kurze Mystery-Folgen im Stil von „X-Faktor: Das Unfassbare“: Drehbuch, Stimmen, Bilder, B-Roll und fertiger Schnitt.

## Pipeline

| Stufe | Was passiert | Modell |
|---|---|---|
| `write` | Autorenraum: 6 Ideen aus zufälligen Zutaten, Auswahl nach Verständlichkeit, frei geschriebenes Drehbuch, Hörprobe, bei Bedarf eine zweite Fassung. Ergebnis in `drehbuch.md`, alle Zwischenschritte in `autorenraum.md` | Fable 5.2 schreibt, Opus 5.5 rät, wählt aus und hört Probe, Sonnet 5.5 überträgt ins Produktionsformat |
| `voices` | Eine eigene Stimme pro Figur aus ihrer Beschreibung | ElevenLabs Voice Design |
| `record` | Alle Zeilen sprechen, Längen messen | ElevenLabs Eleven v4 |
| `direct` | Shot-Liste mit einer sichtbaren Handlung pro Einstellung, passend zu den Längen, feste Positionen und je ein eigener Hintergrund pro Sprecher für Dialoge | Claude Sonnet 5.5 |
| `design` | Character Sheets und Ortsbilder als Referenzen | Nano Banana 3 (OpenRouter) |
| `frames` | Keyframes für B-Roll, pro Dialog eine nahe Zweier-Einstellung und daraus die Gegenschüsse über die Schulter, alles geprüft | Nano Banana 3, Sonnet 5.5 |
| `film` | B-Roll mit Atmo-Ton in 360p, vorher Kostenhochrechnung | Gemini Omni 1.2 Flash (OpenRouter) |
| `render` | Schnitt in 1080p, Lip-Sync für Dialoge, Kamerafahrten, Ducking, Musik, Titel, Filmkorn, Lautheitsnorm | ffmpeg, talkinghead |

### Wie eine Geschichte entsteht

Oberstes Ziel ist, dass jemand die Folge nach einmaligem Hören in drei Sätzen nacherzählen kann. Eine Folge hat rund 450 gesprochene Wörter. Das reicht für eine seltsame Idee und vier bis fünf Ereignisse, die daraus folgen.

1. **Ideen:** Fable schreibt sechs kurze Pitches. Die Prämisse soll ungewöhnlich sein, die Geschichte dahinter klein: ein unmögliches Ding, vier bis fünf Ereignisse, ein Ende, das jeder sofort versteht.
2. **Auswahl:** Opus sieht zuerst nur Titel und Logline und rät, wie jede Folge ausgeht. Danach wählt es in dieser Reihenfolge: Kann man der Geschichte folgen, zieht die Prämisse, sitzt das Ende, gibt es eine Figur, die etwas will, und lässt es sich drehen. Ein unerwartetes Ende ist ein Pluspunkt, aber nur, wenn es genauso leicht zu verstehen ist. Zur Auswahl gehört ein Hinweis, was der Autor weglassen soll.
3. **Drehbuch:** Fable schreibt frei als Text, nicht als JSON: erst einen kurzen Bauplan (das Phänomen, die Figur, die Kette der Ereignisse, das Ende), dann die Szenen. Der Erzähler erzählt in ganzen Sätzen und der Reihe nach. Im Dialog antwortet jede Zeile auf die davor, in ganzen gesprochenen Sätzen. Was für die Handlung zählt, sagt jemand offen aus.
4. **Produktionsfassung:** Sonnet überträgt den Text ins Produktionsformat und ergänzt Aussehen, Kleidung, Stimmen und Orte. Ein Abgleich stellt sicher, dass jeder gesprochene Satz wörtlich aus dem Drehbuch stammt.
5. **Hörprobe:** Opus hört die ganze Folge einmal, erzählt sie nach und vergleicht das Verstandene mit dem Bauplan. Es meldet, wo der Faden riss, wo das Verstandene vom Bauplan abweicht und welche Sätze falsch klangen. Geschmack und die Frage, ob das Ende vorhersehbar war, spielen keine Rolle.
6. **Zweite Fassung:** Nur wenn der Hörer nicht folgen konnte (kleine Anmerkungen zählen nicht) oder harte Vorgaben verletzt sind, schreibt Fable genau einmal neu. Die Geschichte, das Ende, die Figuren und die Orte bleiben. Es wird deutlicher gesagt oder gestrichen, nichts Neues erfunden. Die zweite Fassung geht noch einmal in die Hörprobe. Ist sie schlechter zu verstehen als die erste, wird die erste produziert.

Harte Vorgaben wie ein einziger Erzähler, Dialoge nur von Angesicht zu Angesicht, nur Erwachsene, höchstens vier Figuren und Dialoge ohne Ein-Wort-Zeilen werden automatisch geprüft.

### Wie Bilder und Videos entstehen

- **B-Roll:** Jede Einstellung zeigt, was der Erzähler gerade sagt, als eine gut sichtbare Handlung: Er zählt die Becher, sie tippt in die Kasse, der Löffel hebt sich von allein. Die Kamera ist nah, das Motiv füllt das Bild, und das Startbild zeigt die Figur schon mitten in der Bewegung. Eine Totale gibt es höchstens einmal pro Szene. Die Kamera darf der Handlung langsam folgen (Ranfahrt, Schwenk, kurze Fahrt), aber nichts kommt von außen ins Bild. Der Videoprompt beginnt mit der Handlung und verlangt eine einzige Einstellung ohne Schnitt. Einstellungen dauern 3 bis 6 Sekunden.
- **Dialoge:** Die Regie legt pro Szene fest, wer links und wer rechts sitzt oder steht und welchen Teil des Raums die Kamera hinter jedem Sprecher sieht. Zuerst entsteht eine nahe Zweier-Einstellung von der Seite. Aus ihr entsteht für jeden Sprecher die nahe Gegenaufnahme über die Schulter des Gegenübers. Dabei dreht sich die Kamera: Hinter jedem Sprecher liegt sein eigenes Ende des Raums. Mit derselben Wand hinter beiden wirkt jeder Schnitt, als hätten die zwei die Plätze getauscht. Die Bildprüfung lehnt Gegenaufnahmen ab, bei denen sich die Kamera nicht gedreht hat. Die Zweier-Einstellung läuft 2 Sekunden als Auftakt und zeigt eine Handlung aus der Szene. Jede Dialogzeile bleibt mindestens 2 Sekunden im Bild.
- **Ton:** Der Atmo-Ton der Videoclips ist oft sehr leise. Der Schnitt misst jeden Clip und hebt ihn auf eine hörbare Lautstärke an, ohne zu übersteuern.
- **Auflösung:** `VIDEO_RESOLUTION` in `src/xfaktor/config.py` steht auf `360p`, der günstigsten Stufe. `720p` kostet das Dreifache und zeigt Gesichter und Hände deutlich sauberer.

### Debug-Ausgaben

Jede Folge protokolliert alle Generierungen in `episodes/<id>/debug/`:

- `calls.jsonl` enthält eine Zeile pro Aufruf mit Zeit, Art (`claude`, `image`, `check`, `video`, `speech`, `voice`) und Schlüssel (zum Beispiel `write:first_draft` oder `keyframe:3:1:2` für den zweiten Versuch). Bei Claude stehen dort Systemprompt, Anfrage, Antwort, Modell, Dauer und Kosten, bei Bildern und Videos der vollständige Prompt und die Referenzbilder, bei Bildprüfungen das Urteil.
- `rejected/` enthält jedes Bild, das die Bildprüfung abgelehnt hat, mit der Versuchsnummer im Namen.

Beispiele:

```sh
jq -r 'select(.kind == "image") | [.key, .prompt] | @tsv' episodes/<id>/debug/calls.jsonl
jq -r 'select(.kind == "check" and (.ok | not)) | [.key, .category, .issue] | @tsv' episodes/<id>/debug/calls.jsonl
jq -r 'select(.key == "write:first_draft") | .response' episodes/<id>/debug/calls.jsonl
```

### Was parallel läuft

- Character Sheets und Ortsbilder entstehen gleichzeitig mit Stimmen, Aufnahmen und Regieplan, weil sie nur das Drehbuch brauchen.
- Bis zu `IMAGE_CONCURRENCY` (8) Bilder entstehen gleichzeitig.
- Sobald die Standbilder einer Dialogszene fertig sind, berechnet talkinghead lokal die Lippenbewegungen für bis zu vier Dialogzeilen gleichzeitig. Das Limit gilt über alle Szenen hinweg und lässt sich mit `LIPSYNC_CONCURRENCY` in `src/xfaktor/config.py` anpassen.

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

Im Terminal zeigt Textual den Fortschritt, die geschätzte Restzeit und die Kosten. Titel, Handlung und Auflösung bleiben während der Produktion verborgen. Das Protokoll steht unter der Übersicht. Bei wenig Platz bleibt die letzte Meldung sichtbar. `Ctrl+C` bricht ab. Für die Textausgabe gibt es `--plain`. Mit `uv run xfaktor demo` kannst du die Anzeige ohne API-Aufrufe ausprobieren.

Bei Drehbuch und Regie zeigt die Oberfläche die letzte Aktivität der Verbindung und die Anzahl empfangener Zeichen. Lebenszeichen der Verbindung verlängern das Zeitlimit für die Antwort nicht. Nach 90 Sekunden ohne Fortschritt wird die Restzeit als unklar markiert. Nach 20 Minuten ohne Fortschritt endet der Anfrageversuch. Die Pipeline versucht es höchstens zweimal erneut. Bei einem Timeout beim Schreiben sinkt der Denkaufwand für weitere Versuche von `high` auf `medium`. Erledigte Schritte bleiben gespeichert.

Die Restzeit gilt bis zur gewählten letzten Stufe. Der Autorenraum speichert die Dauer jedes Schritts in `state.json` und schätzt sie für neue Folgen anhand des Medians der letzten Läufe. Für Schritte ohne Messwerte gelten Startwerte. Bis zur Hörprobe fließt eine mögliche zweite Fassung mit halber Dauer ein.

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
- `--research` baut wahre Folgen auf echten Fällen auf, die per Websuche gefunden werden. Ob eine Folge am Ende als wahr oder falsch aufgelöst wird, entscheidet der Zufall vorab. Die Zutaten für die Ideen stehen in `src/xfaktor/ingredients.py`, die verbotenen Klischees in `src/xfaktor/prompts.py` (`CLICHES`). Beide Listen sollen mit der Zeit wachsen.
- Ein Text hinter dem Befehl gibt Thema, Idee oder Vorgaben vor, auch als Pfad zu einer Textdatei. Mit Text startet immer eine neue Folge, ohne Text wird eine unfertige fortgesetzt.
- `--stop-after write` hält nach dem Drehbuch (`episodes/<id>/drehbuch.md`) an. Der nächste Aufruf von `uv run xfaktor` macht weiter.
- Vor den Videos werden die Gesamtkosten hochgerechnet und angezeigt.
- `new` startet eine neue Folge, auch wenn noch eine unfertige existiert. Ist noch eine Folge unfertig, fragt xfaktor vorher nach, ebenso bei einem Aufruf mit Text oder `--research`. `--yes` überspringt die Rückfrage.
- `uv run xfaktor --episode <id>` setzt eine bestimmte Folge fort, `uv run xfaktor list` zeigt alle.
- Dialogbilder bekommen Lippenbewegungen (talkinghead, lokal, kostenlos). `--no-lipsync` schaltet das für eine neue Folge ab. Klappt es bei einem Bild nicht, etwa weil kein Gesicht erkannt wird, bleibt es dort bei der Kamerafahrt. Fertige Lip-Sync-Clips werden in `episodes/<id>/lipsync/` zwischengespeichert, ein neuer Schnitt rechnet sie nicht noch einmal.
- `redo` verwirft Teile (Präfixe wie `still:5:`, `video:3:` oder `direction`), danach erzeugt `uv run xfaktor --episode <id>` sie neu.
- Voice Design legt pro Folge neue Stimmen bei ElevenLabs an. Nach dem Schnitt werden sie automatisch gelöscht, damit die Stimmplätze nicht volllaufen. `cleanup-voices` löscht die Stimmen einer abgebrochenen Folge von Hand. Wer bei einer fertigen Folge Zeilen neu einsprechen lässt, bekommt dafür neu entworfene Stimmen.

## Archiv

`archive/` enthält alle Folgen der alten Version (Videos, Episoden-JSONs, Einzelszenen und die Rohdateien in `archive/content/`) sowie Testläufe. Es ist nicht in Git und darf nicht gelöscht werden.

## Tests

```sh
uv run pytest
```
