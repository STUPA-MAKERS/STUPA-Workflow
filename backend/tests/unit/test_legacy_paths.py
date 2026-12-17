"""(spec 000592): an old German API path answers like its English path."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware import LegacyPathMiddleware, english_api_path


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("/api/admin/privacy/auskunft", "/api/admin/privacy/export"),
        ("/api/meetings/m1/protokollant-handover", "/api/meetings/m1/minute-taker-handover"),
        ("/api/ws/meetings/m1/beamer", "/api/ws/meetings/m1/projector"),
    ],
)
def test_an_old_api_path_maps_to_its_english_path(old: str, new: str) -> None:
    """Every old prefix maps to its English prefix and keeps the rest of the path."""
    assert english_api_path(old) == new


@pytest.mark.parametrize(
    "path",
    [
        "/api/teams",
        # The old paths of the Gremien have no alias: they answer 404 (spec 003074, 000592).
        "/api/gremien",
        "/api/gremien/g1/logo",
        "/api/committees",
        "/api/admin/gremien/g1",
        "/api/admin/committees",
        "/api/public/gremien",
        "/api/meetings/m1",
        "/gremien",
        "/api/admin/privacy/auskunftx",
        "/api/meetings/m1/protokollant-handoverx",
    ],
)
def test_other_paths_stay(path: str) -> None:
    """A prefix matches a whole segment only, and an English path stays as it is."""
    assert english_api_path(path) == path


def test_the_old_path_answers_like_the_new_path() -> None:
    """The route of the English path answers a request to the old path, with the query."""
    app = FastAPI()

    @app.get("/api/meetings/{mid}/minute-taker-handover")
    def handover(mid: str, size: int = 0) -> dict[str, object]:
        return {"mid": mid, "size": size}

    app.add_middleware(LegacyPathMiddleware)
    client = TestClient(app)
    old = client.get("/api/meetings/m1/protokollant-handover?size=2")
    new = client.get("/api/meetings/m1/minute-taker-handover?size=2")
    assert old.status_code == 200
    assert old.json() == new.json() == {"mid": "m1", "size": 2}
