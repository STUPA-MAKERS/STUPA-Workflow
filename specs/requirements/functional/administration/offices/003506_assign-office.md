---
id: "003506"
title: admin.offices and team.roles assign a manual role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/admin
  - backend/app/modules/audit
  - backend/app/shared/permissions.py
  - frontend/src/app/pages/admin/roles
---

# admin.offices and team.roles assign a manual role

Only these persons must be able to add, change and remove a membership of a role with the source `manual`:

| Person | Roles |
| --- | --- |
| A person with `admin.offices` | Each role with the source `manual` of each team. |
| A person with `team.roles` in a team (spec 003583) | Each role with the source `manual` of this team that holds neither `vote.cast` nor `delegation.substitute`. |

Each other person must get 403. The limit for a role with an `admin.` permission (spec 003547) applies to both rows. A request that writes a membership by hand for a role with the source `oidc` must get 422. The rights catalogue must have the permission `admin.offices` with the name "Ämter vergeben" (EN "Assign offices").

Reason: The organisation gives an office after its decision, without an admin of the IdP. A team gives its own roles to its own members. The right to vote and the seat of a substitute follow from an election, so they stay with the organisation.

Test: An integration test adds, changes and removes a membership with `admin.offices`. A person with `team.roles` adds a membership of a role of the own team and gets 201. The same person gets 403 for a role with `vote.cast`, for a role with `delegation.substitute` and for a role of a different team. A person with only `team.manage` gets 403, and a person with neither permission gets 403.
