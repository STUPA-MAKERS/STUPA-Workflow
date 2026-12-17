---
id: "003063"
title: The managers of a team add its members by hand
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-12-15
replaced_by:
  - "003519"
scope:
  - backend/app/modules/teams
  - frontend/src/app/features/teams
---

# The managers of a team add its members by hand

The members of a team that is not an inherent team must be persons that a manager of the team adds or removes by hand. Each member must have the role `member` or `manager`. A team must keep at least one manager, or else an admin manages it.

Reason: A work group has no OIDC group, and its members change often.

Test: A backend test adds a person as `member`, makes the person a `manager` and refuses to remove the last manager.
