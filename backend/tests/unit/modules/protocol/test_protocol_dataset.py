"""The parts of the VS-GRE-PRO-01 dataset of a protocol (spec 003315)."""

from __future__ import annotations

import base64
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

from app.modules.protocol import dataset as ds
from app.modules.voting.schemas import VoteOut


def _motion(**over: Any) -> VoteOut:
    base: dict[str, Any] = {
        "id": uuid4(),
        "status": "closed",
        "result": "passed",
        "question": "Nimmt das Gremium den Antrag an?",
        "tally": SimpleNamespace(counts={"yes": 7, "no": 1, "abstain": 2}),
        "secret": False,
        "kind": "motion",
    }
    return cast("VoteOut", SimpleNamespace(**(base | over)))


def _election(**over: Any) -> VoteOut:
    candidates = [SimpleNamespace(id="a", name="Kim"), SimpleNamespace(id="b", name="Alex")]
    base: dict[str, Any] = {
        "id": uuid4(),
        "status": "closed",
        "question": "Kassenprüfung",
        "secret": True,
        "kind": "election",
        "election": SimpleNamespace(candidates=candidates, seats=1),
        "election_result": SimpleNamespace(
            elected=["a"], counts={"a": 5, "b": 3}, abstentions=1, lot=None
        ),
    }
    return cast("VoteOut", SimpleNamespace(**(base | over)))


def test_a_closed_motion_is_a_decision_with_its_counts() -> None:
    entry = ds.decision_entry(_motion(), "v-1", "TOP")
    assert entry == {
        "id": "v-1",
        "title": "Nimmt das Gremium den Antrag an?",
        "result": "accepted",
        "text": "Nimmt das Gremium den Antrag an?",
        "yes": 7,
        "no": 1,
        "abstain": 2,
        "secret": False,
    }


def test_a_tie_rejects_and_german_keys_count() -> None:
    tally = SimpleNamespace(counts={"ja": 2, "nein": 2})
    entry = ds.decision_entry(_motion(result="tie", tally=tally, question=None), "v", "TOP 3")
    assert entry is not None
    assert (entry["title"], entry["result"], entry["yes"], entry["no"]) == (
        "TOP 3",
        "rejected",
        2,
        2,
    )
    assert "abstain" not in entry and "text" not in entry


def test_an_open_motion_is_no_decision() -> None:
    assert ds.decision_entry(_motion(status="open", result=None), "v", "TOP") is None


def test_an_election_names_the_candidates_and_the_public_only_the_elected() -> None:
    internal = ds.election_entry(_election(), "w", public=False)
    assert internal is not None
    assert internal["candidates"] == [
        {"name": "Kim", "elected": True, "votes": 5},
        {"name": "Alex", "elected": False, "votes": 3},
    ]
    assert (internal["abstain"], internal["by_lot"], internal["seats"]) == (1, False, 1)
    public = ds.election_entry(_election(), "w", public=True)
    assert public is not None
    assert public["candidates"] == [
        {"name": "Kim", "elected": True},
        {"name": ds.NAME_BAR, "elected": False},
    ]
    assert "abstain" not in public
    assert ds.election_entry(_election(election_result=None), "w", public=False) is None


def test_public_names_are_bars() -> None:
    assert ds.names(["Kim", " ", "Alex"], public=False) == ["Kim", "Alex"]
    assert ds.names(["Kim", "Alex"], public=True) == [ds.NAME_BAR, ds.NAME_BAR]


def test_the_anlagen_follow_their_first_link_and_stop_at_the_limit() -> None:
    ids = [uuid4() for _ in range(ds.MAX_ATTACHMENTS + 1)]
    body = "\n".join(f"[Anlage {n}](/api/media/documents/{i})" for n, i in enumerate(ids))
    body += f"\n[nochmal](/api/media/documents/{ids[0]})\n[fehlt](/api/media/documents/{uuid4()})"
    loaded = {f"doc-{i}.pdf": b"%PDF" for i in ids}
    text, attachments = ds.with_attachments(body, loaded)
    assert [a["name"] for a in attachments] == [f"doc-{i}.pdf" for i in ids[:-1]]
    assert attachments[0]["title"] == "Anlage 0"
    assert base64.b64decode(attachments[0]["content"]) == b"%PDF"
    assert f"[nochmal](doc-{ids[0]}.pdf)" in text
    assert f"(/api/media/documents/{ids[-1]})" in text
    assert "[fehlt](/api/media/documents/" in text


def test_the_media_type_comes_from_the_name() -> None:
    assert ds.media_type("img-x.JPG") == "image/jpeg"
    assert ds.media_type("img-x.svg") is None
    assert ds.media_type("noext") is None


def test_the_signature_fields_name_the_keepers_and_the_one_role_holder() -> None:
    """(spec 003350): keepers, the one holder of a role, and an empty line."""
    rows = [
        {"role": "Schriftführung", "signer": "keepers"},
        {"role": "Vorsitz", "signer": "role", "role_key": "chair", "statement": "geprüft"},
        {"role": "Zeuge", "signer": "none"},
        {"signer": "keepers"},
    ]
    assert ds.role_keys(rows) == frozenset({"chair"})
    holders = {"chair": ds.one_holder(["Ada"])}
    fields = ds.signature_fields(rows, ["Bo", "Cy", "Bo"], holders, public=False)
    assert [f["name"] for f in fields] == ["Bo, Cy", "Ada", None]
    assert fields[1]["statement"] == "geprüft"
    public = ds.signature_fields(rows, ["Bo"], holders, public=True)
    assert [f["name"] for f in public] == [None, None, None]


def test_a_role_with_no_or_two_holders_gives_an_empty_line() -> None:
    """(spec 003350): only exactly one holder fills the field."""
    assert ds.one_holder([]) is None
    assert ds.one_holder(["Ada", "Bo"]) is None
    assert ds.one_holder([None]) is None
    rows = [{"role": "Vorsitz", "signer": "role", "role_key": "chair"}]
    assert ds.signature_fields(rows, [], {}, public=False)[0]["name"] is None
