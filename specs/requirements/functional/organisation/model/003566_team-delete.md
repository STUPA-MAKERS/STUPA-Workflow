---
id: "003566"
title: Only a team without history is deleted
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

# Only a team without history is deleted

Only a person with `admin.teams` must be able to delete a team. The delete must get 409 while one of these is true:

- A role of the team has or had a membership, also an ended one (`team_has_history`).
- The team has a child team (`team_has_sub_teams`).
- The team has content: a meeting, a vote, a protocol, a card, an Info text, a Termin, an Event, an Antragsart or a budget (`team_has_content`, for a budget `gremium_has_budget`, spec 000844).

Such a team can only be archived (spec 003567). The delete of a team must delete its roles.

Reason: The memberships of a team are history, and its content is evidence. A team that a person made by mistake has neither and can go.

Test: An integration test makes a team, removes the membership of the maker on the same day and deletes the team with 204. The delete of a team with an ended membership, with a child team or with a card gets 409.
