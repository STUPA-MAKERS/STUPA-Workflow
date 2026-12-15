"""Principals for tests of the team model."""

from __future__ import annotations

from app.shared.permissions import ROOT_FORBIDDEN_PERMISSIONS, TEAM_PERMISSIONS

#: The team permissions that a role of the root team can hold. Held there, each one acts
#: in every team (spec 003538), like the old admin bypass did.
ROOT_TEAM_PERMISSIONS: frozenset[str] = frozenset(TEAM_PERMISSIONS) - ROOT_FORBIDDEN_PERMISSIONS
