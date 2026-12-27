"""What appraising can put on a fish, and finding it in text read off the screen.

MUTATIONS: the 33 that any appraiser can roll all year. EVENT_MUTATIONS only roll while their event
runs. ATTRIBUTES: Shiny and Sparkling come on top of a mutation and are never taken away again;
Big and Giant follow from the new weight (no fixed multiplier).
Sources: fischcalculator.com/guides/mechanics/appraiser (Fisch Wiki tables, checked 1 December 2026),
beebom.com/all-fisch-mutations ("Appraisable" column) for the events and attributes.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Iterable, Optional, Sequence, Tuple

from .screentext import plain

MUTATIONS: Tuple[Tuple[str, Optional[float]], ...] = (
    ("Petrified", 8.0), ("Gusty", 7.5), ("Mourned", 7.5), ("Shrouded", 7.0), ("Bioluminescent", 6.0),
    ("Fallen", 6.0), ("Abyssal", 5.5), ("Mythical", 5.5), ("Spirit", 5.2), ("Greedy", 5.0), ("Boreal", 4.0),
    ("Crimson", 4.0), ("Entrenched", 4.0), ("Vined", 3.5), ("Fossilized", 3.3), ("Hexed", 3.0),
    ("Scorched", 3.0), ("Honey", 2.6), ("Lunar", 2.5), ("Midas", 2.5), ("Electric", 2.1), ("Coral", 1.8),
    ("Silver", 1.8), ("Glossy", 1.6), ("Albino", 1.5), ("Darkened", 1.5), ("Frozen", 1.5), ("Mosaic", 1.5),
    ("Negative", 1.3), ("Translucent", 1.3), ("Amber", 1.2), ("Poisoned", 0.9), ("Decayed", 0.45))

EVENT_MUTATIONS: Tuple[Tuple[str, Optional[float]], ...] = (
    ("Super-Tanned", 10.0), ("Popsicle", 8.16), ("Birthday", 8.0), ("Jingle Bell", 8.0), ("Paradise", 8.0),
    ("Liberty", 7.42), ("Sweet", 7.0), ("Tropical", 7.0), ("Summer", 6.2), ("Lucky Gold", 6.14),
    ("Beached", 6.0), ("Eerie", 6.0), ("Frightful", 6.0), ("Gravy", 6.0), ("Spooky", 6.0),
    ("Gingerbread", 5.0), ("Merry", 5.0), ("Peppermint", 5.0), ("Minty", 3.2), ("Awesome", 3.0),
    ("Ghastly", 3.0), ("Sinister", 2.9), ("New Years", 2.6), ("Festive", 2.4), ("Jolly", 2.2),
    ("Beachy", 2.0), ("Tanned", 1.5))

ATTRIBUTES: Tuple[Tuple[str, Optional[float]], ...] = (
    ("Shiny", 1.85), ("Sparkling", 1.85), ("Big", None), ("Giant", None))

# other tags a fish can carry: only here so that they aren't taken for a wanted one
OTHERS = tuple("""
Tiny, Small, Nice, Naughty, Squished, Wonderstruck, Revitalized, Subspace, Unsellable, Glitched, 67,
Acidic, Aether, Alien, Amped, Anomalous, Apollo's Infliction, Ascended, Ashen Fortune, Astraeus,
Astral, Atlantean, Atomic, Aureate, Aurelian, Aureolin, Aurora, Aurous, Aurulent, Banana, Barnacle,
Batty, Beach Ball, Bellona's Fury, Bellona's Infliction, Blackwater, Blarney, Blessed, Blighted,
Bliss, Bloom, Blossomed, Blue, Blue Moon, Botanic, Bouka, Breezed, Brined, Brother, Brown Wood,
Bubblegum, Bunny, Candy, Carrot, Celestial, Cement, Chaotic, Charred, Chilled, Chlorowoken,
Chocolate, Clockwork, Clover, Colossal Ink, Contraband, Corvid, Cosmos, Counterfeit, Cracked,
Cragged, Creamsicle, Crimsonwrath, Crystalized, Crystalline, Cursed, Cursed Touch, Darkness,
Departed, Dirty, Distraught, Diurnal, Doomsday, Dreaming, Dune, Easter, Electric Shock, Ember,
Emberflame, Embraced, Energy, Evil, Exploded, Fabricated, Fabulous, Female, Firework, Fixer, Floatie,
Flora, Floral, Flowed, Fluttering, Forest Spirit, Forgotten, Fortune, Fragmented, Frostbite,
Frostbitten, Frostnova, Fungal, Fury, Galactic, Galaxy, Gemstone, Glacial, Glowy, Glyphed, Golden,
Golden Part, Gravitas, Green, Green Leaf, Hades' Curse, Hades' Infliction, Harmonized, Haunted,
Heartburst, Heavenly, Honked, Husk, Idol, Igneous, Ignited, Infernal, Jack's Curse, Jackpot,
King's Blessing, Lemon, Levitas, Lightened, Lightning, Lime, Lobster, Lost, Lovely, Lovestruck,
Lucid, Luminescent, Lumpy, Lustrous, Mace, Madness, Magical, Mango, Marrow, Marshmallow, Mastered,
Mayhem, Mesmerized, Mission Specialist, Moon-Kissed, Mossy, Mother Nature, Nebula, Necrotic, Neon,
Nico's Nyantics, Nightmare, Noctic, Nocturnal, Nova, Noxious, Nuclear, Nullified, Oak, Oblivion,
Obsidian, Ocean's Ruin, Olympian, Olympian Infliction, Oscar, Paleontologist, Paranormal, Patriotic,
Permafrost, Phantom, Photical, Pink, Plagued, Poseidon's Blessing, Poseidon's Infliction, Prismatic,
Prismize, Purified, Puritas, Putrid, Quiet, Radiant, Rainbow, Rainbow Cluster, Red, Relic, Requies,
Rhythmic, Rockstar, Rooted, Rose, Rotting, Royal, Rusty, Sacratus, Sanctified, Sand Castled,
Sandstormy, Sandy, Sanguine, Santa, Seasonal, Serene, Shady, Siren's Spite, Skrunkly, Sleet, Sludged,
Smurf, Snowy, Solar, Solarblaze, Soulless, Soultorn, Soultouched, Sour, Sovereign, Spectral, Spicy,
Splashed, Stardust, Starshell, Stone, Stormy, Strawberry, Studded, Sunken, Sunlit, Supersonic,
Surreal, Tainted, Tentacle Surge, Terra, Terro, Tidal, Tiki, Tormented, Toxic, Tryhard, Umbra,
Unlucky, Upside Down, Veilfallen, Venomous, Verdant, Vitalic, Wicked, Wisp, Withered, Wrath, Yellow,
Zeus's Infliction, Zeus's Storm, Northstar, Northstarry, Holly, Squalled, Alpha, Angelic""".replace("\n", " ").strip().split(", "))
KNOWN = tuple(n for g in (MUTATIONS, EVENT_MUTATIONS, ATTRIBUTES) for n, _ in g) + OTHERS

# The colour each one is written in (fischipedia.org/wiki/Mutations, 27 December 2026); two = from left to right.
_HEX = """Petrified 8c8880, Gusty c6e9ff, Mourned 0a1427, Shrouded 364335, Bioluminescent 254a1f 7ee3ff, Fallen 626056,
Abyssal 0c0fd4, Mythical ff5294, Spirit 625195, Greedy ffc226, Boreal 362e27, Crimson 912222, Entrenched 28314a 333c73,
Vined 78ce7a, Fossilized d0b5ff, Hexed a60000, Scorched 471e11, Honey ffb433, Lunar bda9ff, Midas ff9a47,
Electric fff563, Coral de9bff, Silver ceeeff, Glossy 92e2ff, Albino fcfeff, Darkened 3a3d3e, Frozen 83ffe6,
Mosaic fbc1ff, Negative 7567e2, Translucent 87ffbf, Amber ff7433, Poisoned 674991, Decayed 3f3b4b,
Super-Tanned 3e120c, Popsicle 00c8ff, Birthday dabc91, Jingle Bell ffd966, Paradise ff8e5a ff89c2, Liberty ff0000 0000ff,
Sweet ffb0e1, Tropical 5adc3c 53cbff, Summer ffeb7b, Lucky Gold 9fff39 ffde7c, Beached ffcc7b, Eerie 54d372,
Frightful 7b68a5, Gravy 55311f, Spooky dc9751, Gingerbread 8c462b, Merry 16831a, Peppermint ff4949, Minty 80ffb9,
Awesome ff0000, Ghastly 61ff5e, Sinister c8582c, New Years fffb95, Festive ff7c7c, Jolly 105e13, Beachy ffd99d,
Tanned a24a34, Shiny fff0bc, Sparkling fff0bc, Big 8bff89, Giant 8bff89, Alpha 4b8aff, Naughty 421111, Nice 8aff92"""
COLOURS = {n.strip(): tuple(tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in hexes.split())
           for n, hexes in (re.match(r"\s*(.*?)((?: [0-9a-f]{6})+)$", e).groups() for e in _HEX.replace("\n", " ").split(","))}
OUTLINED = ("Mourned", "Decayed")            # dark letters with a white line around them
ROLLED = tuple(n for g in (MUTATIONS, EVENT_MUTATIONS) for n, _ in g)       # a fish has one of these at most

_LOOKS = str.maketrans({"0": "o", "1": "l", "i": "l", "j": "l", "5": "s", "8": "b", "6": "g", "9": "g"})


def _key(text: str) -> str:
    """Letters only; the ones a text reader mixes up are the same."""
    return plain(text).replace(" ", "").translate(_LOOKS).replace("rn", "m")


def _far(a: str, b: str) -> int:
    """How many letters have to change (Levenshtein)."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def _slips(n: int) -> int:
    return 0 if n < 5 else 1 if n < 8 else 2


def find(text: str, wanted: Sequence[str]) -> Optional[str]:
    """The first wanted name that stands in the text as whole words, give or take a misread letter.
    A word that is closer to another tag of the game is that other tag."""
    words = plain(text).split()
    text = plain(text)
    # "Forest Spirit" isn't "Spirit"
    for other in KNOWN:
        o = plain(other)
        if " " in o and f" {o} " in f" {text} " and other not in wanted:
            words = f" {text} ".replace(f" {o} ", " ").split()
    # "Pr ismatic", "BigShiny": also pairs of words, but never a part of a word
    spans = [w for k in (1, 2, 3) for w in ("".join(words[i:i + k]) for i in range(len(words) - k + 1))]
    for name in wanted:
        want = _key(name)
        for span in spans:
            got = _key(span)
            if len(want) >= 11 and len(got) >= 9 \
                    and min(_far(got, want[i:i + len(got)]) for i in range(max(1, len(want) - len(got) + 1))) <= 2 \
                    and all(_far(got, _key(o)) > 2 for o in KNOWN if _key(o) != want):
                return name                   # "(B)ioluminescen(t)" is wider than its square
            if not want or abs(len(got) - len(want)) > 2:
                continue
            d = _far(got, want)
            if d == 0:
                return name
            if d <= _slips(len(want)) and all(_far(got, _key(o)) >= d for o in KNOWN if _key(o) != want):
                return name
    return None


def maybe(text: str, wanted: Iterable[str]) -> Optional[str]:
    """A badly read tag that could still be a wanted one (and is no other known tag)."""
    got = _key(text)
    if len(got) < 3 or find(text, KNOWN):
        return None
    for name in wanted:
        if SequenceMatcher(None, got, _key(name)).ratio() >= 0.6:
            return name
    return None
