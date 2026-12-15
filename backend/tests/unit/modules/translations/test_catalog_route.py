"""GET /api/i18n/catalog/{locale}: the built-in texts with a strong ETag (spec 003700)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.modules.translations.catalog import CATALOG_DIR, catalog_file


def test_catalog_serves_the_package_file_with_a_strong_etag(client: TestClient) -> None:
    resp = client.get("/api/i18n/catalog/de")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/json"
    assert resp.headers["cache-control"] == "no-cache"
    assert resp.headers["etag"] == catalog_file("de").etag
    assert not resp.headers["etag"].startswith("W/")
    assert resp.content == (CATALOG_DIR / "de.json").read_bytes()
    assert json.loads(resp.content)["action.login"] == "Anmelden"


def test_catalog_answers_304_for_a_matching_etag(client: TestClient) -> None:
    etag = client.get("/api/i18n/catalog/en").headers["etag"]
    for header in (etag, f"W/{etag}", f'"other", {etag}', "*"):
        resp = client.get("/api/i18n/catalog/en", headers={"If-None-Match": header})
        assert resp.status_code == 304
        assert resp.content == b""
        assert resp.headers["etag"] == etag


def test_catalog_answers_200_for_another_etag(client: TestClient) -> None:
    resp = client.get("/api/i18n/catalog/en", headers={"If-None-Match": '"stale"'})
    assert resp.status_code == 200
    assert json.loads(resp.content)["action.login"] == "Sign in"


def test_catalog_refuses_a_locale_without_built_in_texts(client: TestClient) -> None:
    resp = client.get("/api/i18n/catalog/fr")
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/problem+json")
