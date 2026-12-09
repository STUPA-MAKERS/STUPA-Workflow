---
id: "002530"
title: An admin can file the final documents that exist
kind: functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-09
scope:
  - backend/app/
  - frontend/src/app/
---

# An admin can file the final documents that exist

The admin page `Paperless` must have the action `Bestehende Dokumente ablegen`. The action must start jobs for each final protocol, each Antrag in an end state and each Haushaltsplan in force that has no filed document, and for each document without `from` that has no filed version. For each document the job must file its current version. The action must start jobs only for a part whose switch is on (spec 002512).

Reason: The integration can go on after years of use. The archive must then also get the documents from before.

Test: A unit test starts the action with one final protocol without a filed document and one with a filed document, and expects one job.
