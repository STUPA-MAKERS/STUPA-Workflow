"""The public holidays of each German Bundesland, as a preset (spec 003608).

The dates and the names come from the library ``holidays``. The preset only fills the
list of free days. No sum reads this module: only the list decides which day is free.
A holiday that holds only in a part of a Bundesland is not in the preset; a person adds
it to the list.
"""

from __future__ import annotations

from datetime import date

import holidays

COUNTRY = "DE"
#: The language of the names of the preset: the default language of the platform.
LANGUAGE = "de"

#: The codes of the regions (ISO 3166-2).
REGIONS: tuple[str, ...] = tuple(
    sorted(f"{COUNTRY}-{code}" for code in holidays.Germany.subdivisions if len(code) == 2)
)


def holidays_of(region: str, year: int) -> list[tuple[date, str]]:
    """Return the public holidays of a region in ``year`` as date and name, by date."""
    found = holidays.country_holidays(
        COUNTRY,
        subdiv=region.removeprefix(f"{COUNTRY}-"),
        years=year,
        language=LANGUAGE,
        categories=(holidays.PUBLIC,),
    )
    return sorted(found.items())
