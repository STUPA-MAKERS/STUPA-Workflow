"""The parts of the dataset of a protocol of the format minutes.

The rules: (spec 003349, 003350, 003351, 003352, 003353).

The document service makes the PDF of a protocol from a dataset of rule 000034 of
STUPA-MAKERS/templates. The first page holds the configured sections of facts of the
Sitzung (spec 003349), the votes are entries of ``decisions`` and ``elections``, and the
text is Markdown that refers to a vote with ``{{decision <id>}}`` or ``{{election <id>}}``,
to an image and to an Anlage by its name in ``images`` and ``attachments``. The signature
fields are configured (spec 003350). The functions here are pure; the service reads the
rows.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

from app.modules.voting.schemas import VoteOut

#: The prefix of the texts of a protocol in the text catalog (spec 003363).
TEXTS: Final = "documents.protocol."
#: The facts of the first page (spec 003349).
FACTS: Final[tuple[str, ...]] = (
    "gremium",
    "date",
    "time",
    "duration",
    "kind",
    "form",
    "place",
    "keepers",
    "quorum",
    "present",
    "excused",
    "absent",
    "guests",
)
#: The facts that name a person: the public document shows a count or nothing (spec 003353).
_NAME_FACTS: Final = frozenset({"present", "excused", "absent"})
#: The signers of a signature field (spec 003350).
SIGNERS: Final[tuple[str, ...]] = ("keepers", "role", "none")

#: The most Anlagen of one protocol (rule 000034 of STUPA-MAKERS/templates).
MAX_ATTACHMENTS: Final = 20

#: A name in the public PDF: a black bar, so the count stays and no name goes out.
NAME_BAR: Final = "████"

_RESULTS: Final[Mapping[str, str]] = {
    "passed": "accepted",
    "rejected": "rejected",
    "tie": "rejected",
}

_MEDIA_TYPES: Final[Mapping[str, str]] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}

_UUID: Final = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_IMAGE_REF: Final = re.compile(rf"\]\(/api/media/images/({_UUID})\)")
_DOCUMENT_LINK: Final = re.compile(rf"\[([^\]\n]*)\]\(/api/media/documents/({_UUID})\)")


def media_type(name: str) -> str | None:
    """The media type of an image file name, or None for another kind of file."""
    return _MEDIA_TYPES.get(name.rsplit(".", 1)[-1].lower()) if "." in name else None


def _b64(content: bytes) -> str:
    return base64.b64encode(content).decode("ascii")


def _count(counts: Mapping[str, int], *keys: str) -> int | None:
    return next((counts[key] for key in keys if key in counts), None)


def decision_entry(view: VoteOut, entry_id: str, heading: str) -> dict[str, Any] | None:
    """The entry of a closed motion in ``decisions``, or None without a result."""
    result = _RESULTS.get(view.result or "")
    if view.status != "closed" or result is None:
        return None
    question = (view.question or "").strip()
    counts = view.tally.counts
    numbers = {
        "yes": _count(counts, "yes", "ja"),
        "no": _count(counts, "no", "nein"),
        "abstain": _count(counts, "abstain", "enthaltung"),
    }
    return {
        "id": entry_id,
        "title": (question or heading)[:500],
        "result": result,
        **({"text": question[:5000]} if question else {}),
        **{key: value for key, value in numbers.items() if value is not None},
        "secret": view.secret,
    }


def election_entry(view: VoteOut, entry_id: str, *, public: bool) -> dict[str, Any] | None:
    """The entry of a closed election in ``elections``, or None without a result.

    The public variant names only the elected candidates, shows each other one as a
    black bar, and gives no vote count.
    """
    election, result = view.election, view.election_result
    if view.status != "closed" or election is None or result is None:
        return None
    elected = frozenset(result.elected)
    candidates = [
        {
            "name": NAME_BAR if public and c.id not in elected else c.name[:200],
            "elected": c.id in elected,
            **({} if public else {"votes": result.counts.get(c.id, 0)}),
        }
        for c in election.candidates
    ]
    return {
        "id": entry_id,
        "office": ((view.question or "").strip() or "-")[:300],
        "candidates": candidates,
        "seats": election.seats,
        **({} if public else {"abstain": result.abstentions}),
        "by_lot": result.lot is not None and result.lot.drawn is not None,
        "secret": view.secret,
    }


def names(values: Sequence[str], *, public: bool) -> list[str]:
    """A list of names; in the public variant one black bar per name."""
    return [NAME_BAR for _ in values] if public else [v[:200] for v in values if v.strip()]


def logo(assets: Mapping[str, bytes], title_logos: Sequence[str]) -> dict[str, str] | None:
    """The first uploaded title logo of the design as the logo of the head, else None."""
    found = next(
        (
            (kind, assets[name])
            for name in title_logos
            if name in assets and (kind := media_type(name)) is not None
        ),
        None,
    )
    return {"media_type": found[0], "content": _b64(found[1])} if found else None


def with_images(body: str, loaded: Mapping[str, bytes]) -> tuple[str, list[dict[str, str]]]:
    """Refer to each loaded image by its name and list the images (``img-<id>.<ext>``).

    An image that did not load keeps its path; the PDF then shows its text.
    """
    by_id = {name.removeprefix("img-").rsplit(".", 1)[0]: name for name in loaded}
    text = _IMAGE_REF.sub(
        lambda m: f"]({by_id[m.group(1)]})" if m.group(1) in by_id else m.group(0), body
    )
    images = [
        {"name": name, "media_type": kind, "content": _b64(content)}
        for name, content in loaded.items()
        if (kind := media_type(name)) is not None
    ]
    return text, images


def with_attachments(body: str, loaded: Mapping[str, bytes]) -> tuple[str, list[dict[str, str]]]:
    """Refer to each loaded PDF by its name and list the Anlagen (``doc-<id>.pdf``).

    The Anlagen come in the order of their first link, at most `MAX_ATTACHMENTS`. A PDF
    that did not load, or one past the limit, keeps its path; the PDF then shows
    "Anlage nicht eingebunden".
    """
    links = [
        (f"doc-{m.group(2)}.pdf", m.group(1))
        for m in _DOCUMENT_LINK.finditer(body)
        if f"doc-{m.group(2)}.pdf" in loaded
    ]
    kept = list(dict.fromkeys(name for name, _ in links))[:MAX_ATTACHMENTS]
    titles = dict(reversed(links))
    text = _DOCUMENT_LINK.sub(
        lambda m: (
            f"[{m.group(1)}](doc-{m.group(2)}.pdf)"
            if f"doc-{m.group(2)}.pdf" in kept
            else m.group(0)
        ),
        body,
    )
    attachments = [
        {
            "name": name,
            "title": (titles[name].strip() or name)[:300],
            "content": _b64(loaded[name]),
        }
        for name in kept
    ]
    return text, attachments


def first_page(
    config: Sequence[Mapping[str, Any]], facts: Mapping[str, str | None], *, public: bool
) -> list[dict[str, Any]]:
    """The configured sections of the first page as sections ``fields`` (spec 003349).

    ``facts`` holds the text of each fact for the internal document; for a name fact the
    public document shows the count, and it leaves out the row ``keepers`` (spec 003353).
    A row without a value and a section without a row are absent.
    """

    def rows(section: Mapping[str, Any]) -> list[dict[str, Any]]:
        return [
            {"label": str(row["label"]), "value": value}
            for row in section.get("rows") or []
            if isinstance(row, Mapping)
            for value in (_fact(row.get("fact"), facts, public=public),)
            if value is not None
        ]

    return [
        {"kind": "fields", **({"title": title} if title else {}), "fields": found}
        for section in config
        for found in (rows(section),)
        if found
        for title in (section.get("title"),)
    ]


def _fact(fact: object, facts: Mapping[str, str | None], *, public: bool) -> str | None:
    if not isinstance(fact, str) or (public and fact == "keepers"):
        return None
    if public and fact in _NAME_FACTS:
        return facts.get(f"{fact}_count")
    return facts.get(fact)


def signature_fields(
    config: Sequence[Mapping[str, Any]],
    keepers: Sequence[str],
    holders: Mapping[str, str | None],
    *,
    public: bool,
) -> list[dict[str, Any]]:
    """The configured signature fields (spec 003350, 003353).

    ``holders`` maps the key of a Gremium role to the name of its one holder.
    """
    names = ", ".join(dict.fromkeys(k for k in keepers if k))[:200] or None
    return [
        {
            "name": None if public else _signer_name(row, names, holders),
            "role": str(row["role"]),
            **({"statement": row["statement"]} if row.get("statement") else {}),
        }
        for row in config
        if isinstance(row, Mapping) and row.get("role")
    ]


def _signer_name(
    row: Mapping[str, Any], keepers: str | None, holders: Mapping[str, str | None]
) -> str | None:
    match row.get("signer"):
        case "keepers":
            return keepers
        case "role":
            return holders.get(str(row.get("role_key")))
        case _:
            return None


def role_keys(config: Sequence[Mapping[str, Any]]) -> frozenset[str]:
    """The keys of the Gremium roles that the signature fields name (spec 003350)."""
    return frozenset(
        str(row["role_key"])
        for row in config
        if isinstance(row, Mapping) and row.get("signer") == "role" and row.get("role_key")
    )


def one_holder(names: Sequence[str | None]) -> str | None:
    """The name of the one holder of a role; ``None`` for no holder or more (spec 003350)."""
    return names[0][:200] if len(names) == 1 and names[0] else None
