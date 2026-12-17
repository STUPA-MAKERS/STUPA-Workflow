---
id: "000462"
title: No agent token gets a human-only permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "000273"
  - "000304"
implementation:
  - backend/app/modules/auth/oauth.py
scope:
  - backend/app/modules/auth/oauth.py
  - backend/app/modules/auth
  - backend/app/deps.py
  - mcp/
  - backend/app/modules/backup
  - backend/worker/backup.py
---

# No agent token gets a human-only permission

`FORBIDDEN_PERMISSIONS` must hold `team.vote.cast`, `team.vote.substitute`, `org.backup.manage`, `org.admin.user.merge` and `org.admin.user.revoke_groups`. No token must get one of them, whatever the scope or the admin status says. An agent can manage votes, but only a person must cast a ballot or take a pool seat.

Reason: Each of them acts for a person or cannot be undone. The holder of `org.backup.manage` can read and replace the whole database.

Test: A unit test resolves the permissions of a token of an admin and finds none of the five keys.
