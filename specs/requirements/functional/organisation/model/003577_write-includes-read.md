---
id: "003577"
title: A permission that writes includes the permission that reads
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A permission that writes includes the permission that reads

A person who holds a permission of the left column in a team must also hold the permission of the right column in that team:

| Permission | Includes |
| --- | --- |
| `team.board.edit`, `team.board.configure` | `team.board.view` |
| `team.meeting.edit`, `team.meeting.run`, `team.meeting.delete_final`, `team.vote.run`, `team.vote.cast`, `team.protocol.edit`, `team.protocol.finalize`, `team.vote.substitute` | `team.meeting.view` |

The catalogue must hold this table, and the holder query (spec 003706) must apply it. No other permission must include a permission. No permission must include `team.view`.

Reason: A role that works on the cards without the read of the board cannot work. With one table in the catalogue, each read checks one key, and a role with only a write permission still works.

Test: A unit test gives a role only `team.board.edit` and finds `team.board.view` in the permissions of its holder. A role with only `team.vote.cast` gives `team.meeting.view`. A role with only `team.board.edit` does not give `team.view`.
