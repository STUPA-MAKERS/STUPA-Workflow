"""The CSP of the SPA in the nginx configuration (spec 003409)."""

from __future__ import annotations

import re
from pathlib import Path

#: The nginx configuration of the web image; from tests/unit/, parents[3] is the repo root.
NGINX_CONF = Path(__file__).resolve().parents[3] / "deploy" / "web" / "nginx.conf"


def _spa_policies() -> list[str]:
    """Every CSP of the SPA: the policies that allow scripts of the own origin."""
    text = NGINX_CONF.read_text(encoding="utf-8")
    policies = re.findall(r'add_header Content-Security-Policy "([^"]+)"', text)
    return [p for p in policies if p.startswith("default-src 'self'")]


def test_spa_frames_only_its_origin_and_blobs() -> None:
    policies = _spa_policies()
    assert len(policies) >= 2
    for policy in policies:
        directives = dict(
            (part.strip().split(" ", 1) + [""])[:2] for part in policy.split(";") if part.strip()
        )
        assert directives["frame-src"] == "'self' blob:"
        assert directives["frame-ancestors"] == "'none'"
