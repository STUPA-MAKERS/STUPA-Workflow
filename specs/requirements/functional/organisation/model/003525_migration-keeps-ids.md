---
id: "003525"
title: The migration to teams keeps the ids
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

# The migration to teams keeps the ids

The migration must keep the id of each Gremium, each free team, each global role and each Gremium role. A Gremium must become a team with the id of the Gremium. The own team of a Gremium must go into this team: each reference to it (boards, Termine, Antragsarten, Events, links) must point to the team of the Gremium after the migration. A table must map the old id of each own team to the id of its Gremium. A request with such an old id must act like a request with the id of the Gremium.

Reason: Flows, webhooks, links and boards hold these ids. A bookmark or a stored link with the old id of an own team must still open the team.

Test: A migration test makes the old rows, runs the migration and finds the same ids and the moved references. A request with the old id of an own team answers the team of the Gremium.
