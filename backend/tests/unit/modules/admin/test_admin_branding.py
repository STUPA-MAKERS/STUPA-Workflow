"""Unit tests without a DB: branding schema validation.

Security contract: a logo must be an image, must not be an inline SVG and must stay
at or below 2 MB. A footer or legal URL must not use the `javascript:` or `data:`
scheme. The server enforces these rules. The frontend gate is only UX.
"""

from __future__ import annotations

import base64
from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.site_config.branding import (
    MAX_FREETEXT_CHARS,
    MAX_LOGO_BYTES,
    Branding,
    BrandingAsset,
)


def _png(url: str = "data:image/png;base64,iVBORw0KGgo=") -> dict[str, Any]:
    """Return a PNG data URL.

    `iVBORw0KGgo=` is exactly the 8-byte PNG signature, so the magic-byte check passes.
    """
    return {"url": url, "filename": "logo.png", "mime": "image/png", "size": 1024}


def test_empty_branding_defaults() -> None:
    b = Branding()
    assert b.logos == {}
    assert b.freetexts.welcome == {}
    assert b.freetexts.submitted_internal == {}
    assert b.freetexts.submitted_external == {}


def test_the_accessibility_statement_defaults_to_the_built_in_draft() -> None:
    """A config without the statement reads as the draft; an edited one stays (spec 000495)."""
    statement = Branding().freetexts.accessibility_statement
    assert set(statement) == {"de", "en"}
    assert "teilweise vereinbar" in statement["de"]
    assert "Schlichtungsstelle" in statement["de"]
    assert "conciliation body" in statement["en"]
    edited = Branding.model_validate({"freetexts": {"accessibilityStatement": {"de": "Text"}}})
    assert edited.freetexts.accessibility_statement == {"de": "Text"}
    with pytest.raises(ValidationError):
        Branding.model_validate({"freetexts": {"accessibilityStatement": {"de": "x" * 10_001}}})


def test_full_branding_roundtrip_by_alias() -> None:
    raw = {
        "logos": {"wordmark": _png(), "imagemark": _png(), "favicon": _png()},
        "copyright": {"de": "© 2026"},
        "legalLinks": [{"label": {"de": "Impressum"}, "url": "https://e.x/impressum"}],
        "freetexts": {
            "loginHint": {"de": "Hinweis"},
            "welcome": {"de": "Willkommen"},
            "support": {"de": "support@x"},
            "emailFooter": {"de": "Fuß"},
            "submittedInternal": {"de": "Danke, **eingereicht**.", "en": "Thanks."},
            "submittedExternal": {"de": "Bitte bestätige die E-Mail."},
        },
    }
    b = Branding.model_validate(raw)
    assert set(b.logos) == {"wordmark", "imagemark", "favicon"}
    dumped = b.model_dump(by_alias=True)
    assert "footerColumns" not in dumped
    assert dumped["freetexts"]["loginHint"] == {"de": "Hinweis"}
    assert dumped["freetexts"]["submittedInternal"]["en"] == "Thanks."
    assert dumped["freetexts"]["submittedExternal"] == {"de": "Bitte bestätige die E-Mail."}
    assert Branding.model_validate(dumped).model_dump(by_alias=True) == dumped


def test_http_and_absolute_logo_urls_allowed() -> None:
    for url in ("https://cdn.x/l.png", "http://cdn.x/l.png", "/assets/l.png"):
        BrandingAsset(url=url, filename="l.png", mime="image/png", size=10)


def test_favicon_ico_allowed() -> None:
    """Allow an ICO favicon.

    The 4-byte ICO header 00 00 01 00 gives the base64 string "AAABAA==". The MIME alias
    of image/x-icon is accepted too.
    """
    BrandingAsset(
        url="data:image/x-icon;base64,AAABAA==",
        filename="favicon.ico",
        mime="image/vnd.microsoft.icon",
        size=10,
    )


@pytest.mark.parametrize(
    "mime",
    ["image/svg+xml", "text/html", "application/pdf", "image/gif"],
)
def test_rejects_non_whitelisted_mime(mime: str) -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(url="https://x/l", filename="l", mime=mime, size=1)


def test_rejects_inline_svg_data_url() -> None:
    """Reject an inline SVG data URL, also with a deliberately wrong MIME."""
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="data:image/svg+xml;base64,PHN2Zz4=",
            filename="l.svg",
            mime="image/png",
            size=10,
        )


def test_rejects_inline_svg_markup() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="<svg onload=alert(1)></svg>",
            filename="l",
            mime="image/png",
            size=10,
        )


def test_data_url_mediatype_must_match_mime() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="data:image/jpeg;base64,/9j/4AAQ",
            filename="l.png",
            mime="image/png",
            size=10,
        )


def test_data_url_disallowed_mediatype() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="data:application/octet-stream;base64,AAAA",
            filename="l",
            mime="image/png",
            size=10,
        )


def test_rejects_unknown_url_scheme() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(url="ftp://x/l.png", filename="l", mime="image/png", size=10)


def test_rejects_oversize_logo() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="https://x/l.png",
            filename="l",
            mime="image/png",
            size=MAX_LOGO_BYTES + 1,
        )


@pytest.mark.parametrize("scheme", ["javascript:alert(1)", "data:text/html,x", "vbscript:x"])
def test_footer_link_rejects_unsafe_url(scheme: str) -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate(
            {"legalLinks": [{"label": {"de": "x"}, "url": scheme}]}
        )


def test_branding_forbids_extra_keys() -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate({"bogus": 1})


def test_unknown_logo_slot_rejected() -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate({"logos": {"banner": _png()}})


def test_data_url_real_bytes_exceed_cap_rejected() -> None:
    """The real byte count decides because the server distrusts the client `size` field."""
    big = b"\x89PNG\r\n\x1a\n" + b"\x00" * (MAX_LOGO_BYTES + 1)
    url = "data:image/png;base64," + base64.b64encode(big).decode()
    with pytest.raises(ValidationError):
        BrandingAsset(url=url, filename="l.png", mime="image/png", size=0)


def test_png_declared_but_svg_bytes_rejected() -> None:
    """The magic-byte sniff rejects an SVG in base64 that claims to be image/png."""
    svg = base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>").decode()
    with pytest.raises(ValidationError):
        BrandingAsset(
            url=f"data:image/png;base64,{svg}", filename="l.png", mime="image/png", size=10
        )


def test_png_declared_but_jpeg_bytes_rejected() -> None:
    jpeg = base64.b64encode(b"\xff\xd8\xff\xe0\x00\x10").decode()
    with pytest.raises(ValidationError):
        BrandingAsset(
            url=f"data:image/png;base64,{jpeg}", filename="l.png", mime="image/png", size=10
        )


def test_non_base64_data_url_rejected() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="data:image/png,rawbytes", filename="l.png", mime="image/png", size=10
        )


def test_invalid_base64_payload_rejected() -> None:
    with pytest.raises(ValidationError):
        BrandingAsset(
            url="data:image/png;base64,@@not-base64@@",
            filename="l.png", mime="image/png", size=10,
        )


def test_overlong_freetext_rejected() -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate(
            {"freetexts": {"welcome": {"de": "x" * (MAX_FREETEXT_CHARS + 1)}}}
        )


@pytest.mark.parametrize("key", ["submittedInternal", "submittedExternal"])
def test_overlong_submitted_text_rejected(key: str) -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate({"freetexts": {key: {"en": "x" * (MAX_FREETEXT_CHARS + 1)}}})


def test_stored_footer_columns_are_dropped() -> None:
    raw = {"footerColumns": [{"label": {"de": "Links"}, "links": []}], "copyright": {"de": "©"}}
    b = Branding.model_validate(raw)
    assert "footerColumns" not in b.model_dump(by_alias=True)
    assert b.copyright == {"de": "©"}
    assert Branding.model_validate(Branding()).copyright == {}


def test_overlong_footer_label_rejected() -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate(
            {"legalLinks": [{"label": {"de": "y" * 600}, "url": "https://e.x"}]}
        )


def test_overlong_copyright_rejected() -> None:
    with pytest.raises(ValidationError):
        Branding.model_validate({"copyright": {"de": "z" * 600}})
