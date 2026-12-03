---
id: "003285"
title: The meeting settings hold the rules of the statute
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - backend/app/modules/meetings
  - frontend/src/app/pages/admin
---

# The meeting settings hold the rules of the statute

The meeting settings (spec 000917) must also hold these values with these start values:

| Value | Start value | Effect |
| --- | --- | --- |
| `planVoteRule` | `members_majority` | the rule of a vote on a Haushaltsplan or a Nachtrag (spec 000899) |
| `circularVoteRule` | `members_majority` | the rule of an Umlaufverfahren (spec 000914) |
| `guestsWatchWithQuorum` | on | guests of a meeting of a Gremium with a quorum only watch (spec 000905) |
| `attendanceKinds` | `ordinary` | the meeting kinds that the attendance counts and exports (spec 000920), (spec 000923) |

A rule value must be one of the majorities of the votes. `attendanceKinds` must hold at least one meeting kind. The admin page "Sitzungen" must edit the values with the permission `admin.deadlines`. A change must write an audit entry.

Reason: These rules come from one statute. The start values keep the behaviour of today, and another student body sets its own rules without a release.

Test: An integration test of the settings route saves each value and reads it back, and a vote on a plan takes the stored rule.
