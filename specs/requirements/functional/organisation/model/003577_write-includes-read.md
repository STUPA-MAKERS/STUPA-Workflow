---
id: "003577"
title: A permission that writes includes the permission that reads
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
structures:
  - "003513"
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A permission that writes includes the permission that reads

A person who holds a permission of the left column in a team must also hold the permission of the right column in that team:

| Permission | Includes |
| --- | --- |
| `todo.write`, `todo.configure` | `todo.read` |
| `agenda.write`, `session.manage`, `meeting.delete_finalized`, `vote.manage`, `vote.cast`, `protocol.write`, `protocol.finalize`, `delegation.substitute` | `meeting.view` |

The catalogue must hold this table, and the holder query (spec 003522) must apply it. No other permission must include a permission. No permission must include `team.view`.

Reason: A role that works on the cards without the read of the board cannot work. With one table in the catalogue, each read checks one key, and a role with only a write permission still works.

Test: A unit test gives a role only `todo.write` and finds `todo.read` in the permissions of its holder. A role with only `vote.cast` gives `meeting.view`. A role with only `todo.write` does not give `team.view`.
