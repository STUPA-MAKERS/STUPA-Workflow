---
id: "003546"
title: org.admin.role.manage edits each role and team.role.manage edits the roles of its team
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

# org.admin.role.manage edits each role and team.role.manage edits the roles of its team

A person with `org.admin.role.manage` must be able to make, change and delete each role of each team. A person with `team.role.manage` in a team must be able to make, change and delete the roles of this team (spec 003583). Without `org.admin.role.manage`, such a person must get 403 for each of these requests:

- A request that gives a role `team.vote.cast` or `team.vote.substitute`.
- A change or a delete of a role that holds `team.vote.cast` or `team.vote.substitute`.
- A request that sets the source of a role to `oidc`.

A role that a person makes without `org.admin.role.manage` must have the source `manual`. Each make, change and delete of a role must go into the audit log.

Reason: A team organises its own roles without an admin. The right to vote and the seat of a substitute follow from an election, so only an admin of the organisation gives them.

Test: An integration test makes a role with `team.board.edit` as a person with `team.role.manage` and gets 201. The same person gets 403 for a role with `team.vote.cast`, for a change of a role that holds `team.vote.substitute` and for a role of a different team. A person with `org.admin.role.manage` gets 201 for each.
