---
id: "003539"
title: The role admin of the root team holds each organisation permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "000155"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The role admin of the root team holds each organisation permission

The role `admin` of the root team must hold each permission of the scope `organisation`. The keys `org.staff.absence.view`, `org.staff.approve` and `org.staff.manage` are the exception: the role `admin` holds one of them only when a person with `org.admin.role.manage` gives it (spec 003601). No person must be able to take such a permission from it. It must hold a permission of the scope `team` only when a person with `org.admin.role.manage` gives it, and never `team.vote.cast` or `team.vote.substitute` (spec 003578). The roles `admin` and `member` of the root team must not be deletable (409).

Reason: An admin must be able to repair each configuration. A vote belongs to the members of a team, so the role `admin` must not vote in each team by default.

Test: An integration test removes a permission of the scope `organisation` from the role `admin` and gets 409. A person with only the role `admin` has no `team.vote.cast` in a team. A delete of `admin` or `member` gets 409. A person with only the role `admin` does not hold `org.staff.manage`.
