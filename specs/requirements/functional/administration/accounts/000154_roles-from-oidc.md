---
id: "000154"
title: A membership has a fixed list of write paths
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "000266"
  - "000387"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/deps.py
  - mcp/
---

# A membership has a fixed list of write paths

Only these paths must write a membership (spec 003518):

- The OIDC sync, for a role with the source `oidc` (spec 003555).
- A person who assigns a role with the source `manual` (spec 003506, 003547), and the revert of such a change (spec 003551).
- The bootstrap of the admins, for the role `admin` of the root team.
- The make of a team, for its maker (spec 003545).
- The archive of a team (spec 003567), the merge of accounts (spec 003511) and the erasure of an account (spec 003558).

The platform must not have another write path for a membership.

Reason: Each path has its own rule for who may write and what the audit log shows. A path outside the list gives a role without these rules.

Test: A review and an import-linter contract find no write of the membership tables outside the module `teams`. An integration test gets 422 for a membership by hand of a role with the source `oidc`.
