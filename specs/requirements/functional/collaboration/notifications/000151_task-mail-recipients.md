---
id: "000151"
title: Task mails go only to who can act
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/flow/actionable.py
scope:
  - backend/app/modules/notifications
  - frontend/src/app/pages/account
---

# Task mails go only to who can act

A mail about a task must go only to the persons who can act on the current state of the Antrag. Such a person can read the Antrag and can fire a `requires_action` transition or still cast a ballot in an open vote. A member who can only read the Antrag must get no mail. The platform must find these persons with the holder query (spec 003706, 003557).

Reason: A mail that asks for an action is noise for a person who cannot act.

Test: An integration test sends a task mail and finds the candidate of the transition in the addresses and a member who only reads not.
