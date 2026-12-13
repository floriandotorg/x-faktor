import random

CATEGORIES: dict[str, list[str]] = {
    "era": [
        "1958", "1966", "1973", "1977", "1983", "1987", "the summer of 1990", "1994", "1999", "2001", "2006",
        "2011", "2016", "2020", "the present day",
    ],
    "setting": [
        "a motorway maintenance depot at night", "a night ferry across the Baltic", "a lottery hotline call centre",
        "an ice-cream parlour in deep winter", "a driving school", "a 24-hour car wash",
        "a late-night radio call-in show", "a taxidermy workshop", "a bowling alley on its last night",
        "a crematorium", "a ski lift in summer", "a hospital laundry", "a model railway club",
        "a fishing trawler in a storm", "a long-distance night bus", "a show home on an empty new estate",
        "a funfair ghost train", "a dating agency for seniors", "an escape room", "a tanning salon",
        "a cuckoo clock factory", "a former border checkpoint", "a luxury hotel for dogs",
        "a karaoke bar on the Reeperbahn", "a wax museum", "a supermarket at closing time", "a TV quiz show",
        "a lighthouse turned holiday flat", "an allotment garden colony", "a wedding in a castle hotel",
    ],
    "protagonist": [
        "a newspaper deliverer on the night round", "an ambitious estate agent", "a debt collector", "a children's party clown",
        "a night-shift taxi driver", "a disgraced TV chef", "a washed-up former chess prodigy",
        "a lottery winner", "a wedding photographer", "a pathologist", "a con man posing as a medium",
        "a bored security guard", "a long-haul truck driver", "a police diver", "a florist with a secret",
        "a priest who has lost his faith", "a radio DJ", "an influencer chasing views",
        "a professional mourner", "a locksmith", "a bus driver on the last route", "a pig farmer",
        "a former boxing champion", "a hotel night porter", "a driving instructor", "a tax inspector",
        "a school caretaker who runs a betting ring", "a hairdresser", "a magician's assistant", "a ferry captain",
    ],
    "tone": [
        "darkly comic", "pulpy and lurid", "melancholic and tender", "paranoid thriller", "grotesque",
        "fairy-tale cruel", "absurd but played dead serious", "romantic and eerie", "morally ambiguous",
        "campy 1980s TV horror", "feverish and hallucinatory", "bittersweet and warm",
    ],
    "twist": [
        "poetic justice hits the protagonist", "the helper turns out to be the cause",
        "the supernatural rewards the wrong person", "an echo across decades repeats itself",
        "a mistaken identity changes everything", "the victim was the villain",
        "the protagonist caused it all in the first place", "a happy ending turns sinister",
        "a sinister setup turns into a miracle", "an animal or an outsider knew all along",
        "an impossibly precise coincidence", "the ending reveals a second, bigger mystery",
    ],
    "motif": [
        "a jukebox", "a goldfish", "a vending machine", "a wrong-number phone call", "a parking ticket",
        "a lottery ticket", "a navigation system voice", "an answering machine tape", "a Polaroid camera",
        "a garden gnome", "a tattoo", "a smart speaker", "a pacemaker", "a wedding cake", "a weather forecast",
        "a crossword puzzle", "a bus timetable", "a parrot", "a wig", "a crash test dummy", "a breathalyser",
        "a fortune cookie", "a snow globe", "a dentist's X-ray",
    ],
}


def draw(count: int, rng: random.Random) -> list[dict[str, str]]:
    picks = {category: rng.sample(values, count) for category, values in CATEGORIES.items()}
    return [{category: picks[category][n] for category in CATEGORIES} for n in range(count)]
