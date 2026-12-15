---
id: "003546"
title: admin.roles edits each role and team.roles edits the roles of its team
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

# admin.roles edits each role and team.roles edits the roles of its team

A person with `admin.roles` must be able to make, change and delete each role of each team. A person with `team.roles` in a team must be able to make, change and delete the roles of this team (spec 003583). Without `admin.roles`, such a person must get 403 for each of these requests:

- A request that gives a role `vote.cast` or `delegation.substitute`.
- A change or a delete of a role that holds `vote.cast` or `delegation.substitute`.
- A request that sets the source of a role to `oidc`.

A role that a person makes without `admin.roles` must have the source `manual`. Each make, change and delete of a role must go into the audit log.

Reason: A team organises its own roles without an admin. The right to vote and the seat of a substitute follow from an election, so only an admin of the organisation gives them.

Test: An integration test makes a role with `todo.write` as a person with `team.roles` and gets 201. The same person gets 403 for a role with `vote.cast`, for a change of a role that holds `delegation.substitute` and for a role of a different team. A person with only `team.manage` gets 403. A person with `admin.roles` gets 201 for each.
