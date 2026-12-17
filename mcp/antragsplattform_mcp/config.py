"""Runtime configuration: the platform URL and the requested scope, set at MCP setup.

`ANTRAGSPLATTFORM_URL` (required) holds the platform base URL, for example
`https://antrag.uni.de`. `ANTRAGSPLATTFORM_SCOPE` (optional) holds a space-separated
OAuth scope list and defaults to the full curated set. The server still caps the granted
rights at the RBAC permissions of the logged-in user, intersected with the scope.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

CLIENT_ID = "antragsplattform-mcp"

# When you download the package from a running platform, the server injects a _baked.py
# with BASE_URL set to its PUBLIC_BASE_URL. The package then wires itself up and needs
# no ANTRAGSPLATTFORM_URL variable. A repository checkout has no _baked.py, so there you
# must set that variable.
try:
    from ._baked import BASE_URL as _BAKED_URL  # type: ignore[import-not-found]
except Exception:
    _BAKED_URL = ""

# Ask for the full curated set by default. The server caps the grant at the rights of the
# user and never grants team.vote.cast, because only a human may cast a ballot. The scope also
# caps the team rights: `meetings:write` lets team.meeting.run, team.protocol.edit and
# team.protocol.finalize through, `votes:write` lets team.vote.run through, `todos:write` lets
# team.board.edit and team.board.configure through, `read` lets team.board.view through,
# `teams:write` lets team.info.edit and team.member.notify through (the Info tab of a
# Team and the message to its members). The set mirrors the platform's
# `oauth.DEFAULT_SCOPE`. Narrow it with ANTRAGSPLATTFORM_SCOPE.
# The opt-in scope `paperless:use` (the links with Paperless documents) is in the default
# too: the consent page shows it only to a holder of org.integration.paperless.use and starts it
# unticked, so the person ticks it on purpose. The opt-in
# scope `nextcloud:use` (links with Nextcloud files, read with the Nextcloud account of
# the person) is in the default as well, and starts unticked for each person. The same
# holds for the opt-in scope `staff:use` (the own data of the feature Personal).
DEFAULT_SCOPE = (
    "read applications:write votes:write budget:write meetings:write "
    "todos:write teams:write paperless:use nextcloud:use staff:use forms:write flows:write "
    "admin:write"
)


@dataclass(frozen=True)
class Config:
    base_url: str
    scope: str

    @classmethod
    def from_env(cls) -> Config:
        # The environment variable wins. Otherwise use the URL baked in at download time.
        base = (os.environ.get("ANTRAGSPLATTFORM_URL", "").strip() or _BAKED_URL).strip()
        if not base:
            raise SystemExit(
                "No platform URL — set ANTRAGSPLATTFORM_URL, or download the package "
                "from your platform (it auto-wires the URL)."
            )
        scope = os.environ.get("ANTRAGSPLATTFORM_SCOPE", "").strip() or DEFAULT_SCOPE
        return cls(base_url=base.rstrip("/"), scope=scope)

    @property
    def api(self) -> str:
        return f"{self.base_url}/api"

    def token_path(self) -> Path:
        """Return the token cache path for this platform URL.

        The path is `~/.config/antragsplattform-mcp/token-<hash>.json`.
        """
        key = hashlib.sha256(self.base_url.encode("utf-8")).hexdigest()[:16]
        root = (
            Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
            / "antragsplattform-mcp"
        )
        # Mode 0700: the directory holds per-URL token caches, which are secrets. Keep it
        # owner-only. The mkdir mode applies only at creation and the umask masks it. It
        # does NOT tighten a directory that already exists and may be world-listable. The
        # chmod below enforces 0700 in that case.
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Best effort: a non-owner or an exotic file system can reject chmod. The
        # token files themselves go to disk with mode 0600 through os.open and
        # os.replace, so the secrets stay safe.
        with contextlib.suppress(OSError):
            os.chmod(root, 0o700)
        return root / f"token-{key}.json"
