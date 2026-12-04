---
id: "000914"
title: A Gremium can decide by Umlaufverfahren
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - backend/app/modules/voting/circular.py
  - frontend/src/app/features/voting/new-poll-dialog/new-poll-dialog.component.ts
scope:
  - backend/app/modules/voting
  - frontend/src/app/features/voting
---

# A Gremium can decide by Umlaufverfahren

A vote without a meeting must be able to have the kind "Umlaufverfahren" (`circular`). Such a vote must be a motion with the rule of the setting `circularVoteRule` (spec 003285). Its cast window must be at least `circularMinDays` days (spec 000917). It must take no ballot of a delegation and no guest ballot.

Reason: A statute allows an urgent Beschluss outside a Sitzung under such conditions, and it names the majority. The majority is a setting, because each statute names its own.

Test: An integration test that creates a circular vote with a short window and gets 422.
