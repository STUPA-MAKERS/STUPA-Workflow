---
id: "003270"
title: A bulk action runs each Antrag in its own transaction
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - backend/app/modules/applications
scope:
  - backend/app/modules
---

# A bulk action runs each Antrag in its own transaction

A bulk action on Anträge must run each Antrag in its own transaction. An error at one Antrag must not stop the others. The answer must list each Antrag with its result, which the result list of (spec github.com/STUPA-MAKERS/ui-kit:001703) shows.

Reason: An all-or-nothing action fails the whole round for one changed Antrag.

Test: A backend integration test runs a bulk action with one failing Antrag and checks the result list.
