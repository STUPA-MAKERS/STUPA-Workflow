---
id: "003515"
title: A team has five features that are on or off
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

# A team has five features that are on or off

Each team must have the features `meetings`, `substitutes`, `board`, `info` and `calendar`. Each feature must be on or off. A feature must give these parts:

| Feature | Parts of the team |
| --- | --- |
| `meetings` | The meetings, the votes, the quorum, the attendance, the delegations and the protocols; the tabs Sitzungen, Beschlüsse and Anwesenheit; the meeting settings; the choice of the team at an Antragsart. |
| `substitutes` | The substitute pool of the team (spec 003524). |
| `board` | The board of the team and the tab Board (spec 003067). |
| `info` | The Info text and the links of the team and the tab Info (spec 001010, 003077). |
| `calendar` | A Termin can invite the team (spec 003069), and the Kalender shows the Termine of the team to its members. |

Reason: The features make a Gremium: a team with `meetings` on acts like a Gremium. Each team shows only what it uses.

Test: A unit test reads the five feature keys from the model. An integration test switches each feature on and finds the parts of the table.
