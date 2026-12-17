---
id: "003561"
title: The migration switches on the features that a team used
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The migration switches on the features that a team used

The migration must set the features of each team as follows:

| Team | Features that are on |
| --- | --- |
| The team of a Gremium | `meetings`, `board`, `info`, `calendar`, and `substitutes` when the Gremium has an entry in its substitute pool. |
| A free team | `board`, `info`, `calendar`. |
| The root team | `calendar`. |

Reason: No page and no action that a team has before the migration must go away with it.

Test: A migration test makes a Gremium with a pool entry, a Gremium without one and a free team, runs the migration and reads the features of the table.
