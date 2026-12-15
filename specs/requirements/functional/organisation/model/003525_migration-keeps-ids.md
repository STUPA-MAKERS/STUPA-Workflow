---
id: "003525"
title: The migration to teams keeps the ids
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

# The migration to teams keeps the ids

The migration must keep the id of each Gremium, team, global role and Gremium role. A Gremium must become a team with the feature `meetings` on, and `substitutes` on when it has a substitute. The own team of a Gremium must go into the team of the Gremium: each reference to it (boards, calendars, Antragsarten, events, links) must point to the team of the Gremium after the migration. The global roles must become roles of the root team. Each row of the old member and mapping tables must become a membership or a mapping. The platform must keep the old tables until the last stage and must not delete them in the same release as the migration.

Reason: Flows, webhooks, links and boards hold these ids. The old tables let a stage go back.

Test: A migration test makes the old rows, runs the migration and finds the same ids, the memberships and the moved references. An integration test compares the permissions of each person before and after.
