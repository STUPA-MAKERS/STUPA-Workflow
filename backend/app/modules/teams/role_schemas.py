"""Schemas of the team roles and of the derived memberships.

The admin routes answer with them, and `team_roles` builds them.
"""

from __future__ import annotations

#: A role key (global and team role): a lowercase letter, then lowercase letters,
#: digits and underscores. Seeds, migrations and the forced team roles use it as the
#: stable handle, so the update schemas have no key.
ROLE_KEY_PATTERN = r"^[a-z][a-z0-9_]*$"
