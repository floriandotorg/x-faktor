from xfaktor.models import Character, Line, Location, Scene, Screenplay


def character(id: str, name: str = "", age: int = 40) -> Character:
    return Character(
        id=id, name=name or id.title(), role="x", age=age, gender="female", appearance=f"face of {id}",
        wardrobe=f"coat of {id}", voice="x",
    )


def narration(text: str = "Ich war dort.", speaker: str = "anna", characters: list[str] | None = None) -> Scene:
    return Scene(
        kind="narration", location="laden", time="night", characters=characters or ["anna"], action="Nur im Bild",
        lines=[Line(speaker=speaker, text=text)],
    )


def dialogue(lines: list[tuple[str, str]], characters: list[str] | None = None) -> Scene:
    return Scene(
        kind="dialogue", location="laden", time="night", characters=characters or ["anna", "bert"], action="x",
        lines=[Line(speaker=speaker, text=text) for speaker, text in lines],
    )


def screenplay(scenes: list[Scene]) -> Screenplay:
    return Screenplay(
        title="t", logline="l", is_true=True, characters=[character("anna"), character("bert")],
        locations=[Location(id="laden", name="Laden", look="a shop with a long counter and many shelves")],
        scenes=scenes,
    )
