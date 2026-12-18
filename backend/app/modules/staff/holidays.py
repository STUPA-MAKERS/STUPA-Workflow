"""The public holidays of each German Bundesland, as a preset (spec 003608).

The preset only fills the list of free days. No sum reads this module: only the list
decides which day is free. A holiday that holds only in a part of a Bundesland is not
in the preset; a person adds it to the list.
"""

from __future__ import annotations

from datetime import date, timedelta

#: The codes of the regions (ISO 3166-2).
REGIONS: tuple[str, ...] = (
    "DE-BB",
    "DE-BE",
    "DE-BW",
    "DE-BY",
    "DE-HB",
    "DE-HE",
    "DE-HH",
    "DE-MV",
    "DE-NI",
    "DE-NW",
    "DE-RP",
    "DE-SH",
    "DE-SL",
    "DE-SN",
    "DE-ST",
    "DE-TH",
)

_ALL = frozenset(REGIONS)
_REFORMATION = frozenset(
    {"DE-BB", "DE-HB", "DE-HH", "DE-MV", "DE-NI", "DE-SH", "DE-SN", "DE-ST", "DE-TH"}
)

#: Each holiday with a fixed date: key, month, day and the regions.
_FIXED: tuple[tuple[str, int, int, frozenset[str]], ...] = (
    ("new_year", 1, 1, _ALL),
    ("epiphany", 1, 6, frozenset({"DE-BW", "DE-BY", "DE-ST"})),
    ("womens_day", 3, 8, frozenset({"DE-BE", "DE-MV"})),
    ("labour_day", 5, 1, _ALL),
    ("assumption", 8, 15, frozenset({"DE-SL"})),
    ("childrens_day", 9, 20, frozenset({"DE-TH"})),
    ("german_unity", 10, 3, _ALL),
    ("reformation_day", 10, 31, _REFORMATION),
    ("all_saints", 11, 1, frozenset({"DE-BW", "DE-BY", "DE-NW", "DE-RP", "DE-SL"})),
    ("christmas_1", 12, 25, _ALL),
    ("christmas_2", 12, 26, _ALL),
)

#: Each holiday that moves with Easter: key, days after Easter Sunday and the regions.
_EASTER: tuple[tuple[str, int, frozenset[str]], ...] = (
    ("good_friday", -2, _ALL),
    ("easter_monday", 1, _ALL),
    ("ascension", 39, _ALL),
    ("whit_monday", 50, _ALL),
    (
        "corpus_christi",
        60,
        frozenset({"DE-BW", "DE-BY", "DE-HE", "DE-NW", "DE-RP", "DE-SL"}),
    ),
)

#: The keys of the holidays; the UI text ``staff.holiday.<key>`` names each (spec 003633).
KEYS: tuple[str, ...] = (
    *(key for key, *_ in _FIXED),
    *(key for key, *_ in _EASTER),
    "repentance_day",
)


def easter(year: int) -> date:
    """Return Easter Sunday of ``year`` in the Gregorian calendar."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    j, k = c // 4, c % 4
    m = (a + 11 * h) // 319
    r = (2 * e + 2 * j - k - h + m + 32) % 7
    month = (h - m + r + 90) // 25
    return date(year, month, (h - m + r + month + 19) % 32)


def repentance_day(year: int) -> date:
    """Return the Wednesday before 23 November of ``year``."""
    day = date(year, 11, 22)
    return day - timedelta(days=(day.weekday() - 2) % 7)


def holidays_of(region: str, year: int) -> list[tuple[date, str]]:
    """Return the public holidays of a region in ``year`` as date and key, by date."""
    sunday = easter(year)
    return sorted(
        (
            *((date(year, m, d), key) for key, m, d, regions in _FIXED if region in regions),
            *(
                (sunday + timedelta(days=offset), key)
                for key, offset, regions in _EASTER
                if region in regions
            ),
            *([(repentance_day(year), "repentance_day")] if region == "DE-SN" else []),
        )
    )
