---
id: "003542"
title: The permissions of the roles of a person add up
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

# The permissions of the roles of a person add up

A person can hold several roles in one team and roles in several teams. The permissions of all valid roles of a person must add up. A count of persons must count a person once, whatever the number of the roles of the person.

Reason: A Vorsitz is also a member. Two roles must not make two votes or two seats in the quorum.

Test: An integration test gives a person two roles in one team and finds the permissions of both. The quorum of a meeting counts the person once.
