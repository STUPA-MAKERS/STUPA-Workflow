---
id: "003381"
title: A team can name its Vorsitz role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/teams
---

# A team can name its Vorsitz role

In the meeting settings of a team with `meetings` on, a person with `org.admin.team.manage` must be able to choose one role of this team as the Vorsitz role, or no role. The team must store the choice as a reference to the role. A role of a different team must get 422. The delete of the role must get 409 while the team names it (spec 003544). The platform must not set a Vorsitz role itself. The change must go into the audit log like the other settings of a team.

Reason: The roles of a team are its own configuration, and each team has its own name for its Vorsitz. Only the team can say which of its roles is the Vorsitz. The holders of the role come from its memberships (spec 003518), so the holder stays current without a second change.

Test: An integration test sets a role of the team as the Vorsitz role and reads it back. A role of a different team gets 422. The delete of the role gets 409.
