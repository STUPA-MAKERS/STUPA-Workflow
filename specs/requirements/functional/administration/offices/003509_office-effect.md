---
id: "003509"
title: A change of a membership acts without a new login
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/deps.py
---

# A change of a membership acts without a new login

An add, a change and a removal of a membership, from each source, must act on the next request of the person. It must need no new login. It must also act on the next request with an OAuth token of the person.

Reason: A change of the holder must act at once. A token of an agent must not keep a right that the person lost.

Test: An integration test adds a membership and finds the permission on the next request of the same session and of an OAuth token. After the removal, the next request has the permission no more.
