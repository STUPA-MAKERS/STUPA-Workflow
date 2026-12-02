---
id: "000899"
title: The vote on a Haushaltsplan uses the rule of the settings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
tests:
  - "backend/tests/integration/modules/livevote/test_plan_agenda_vote.py:test_the_item_of_a_plan_takes_one_motion_of_the_members"
  - "frontend/src/app/features/meetings/vote-open-dialog/vote-open-dialog.component.spec.ts:VoteOpenDialogComponent"
implementation:
  - backend/app/modules/livevote/vote_build.py
  - frontend/src/app/features/meetings/vote-open-dialog/vote-open-dialog.component.html
scope:
  - backend/app/modules/voting
  - backend/app/modules/livevote
  - backend/app/modules/budget
---

# The vote on a Haushaltsplan uses the rule of the settings

A vote on a Haushaltsplan or a Nachtrag (spec 000838) must use the rule of the setting `planVoteRule` (spec 003282). The server must set the rule, and the form must not offer a different rule.

Reason: A statute asks for a fixed majority for the Haushaltsplan and its Nachträge, for example the "Mehrheit der Mitglieder". The rule is a setting, because each statute names its own.

Test: An integration test that creates the vote of a plan step.
