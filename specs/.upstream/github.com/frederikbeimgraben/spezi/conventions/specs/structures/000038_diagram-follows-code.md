---
id: "000038"
title: A change of the structure changes the diagram
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
implementation:
  - specs/
scope:
  - specs/
---

# A change of the structure changes the diagram

A change of the code can add, remove or rename an element of a structure spec or a relation between two elements. Such a change must change the diagram in the same pull request.

Reason: A diagram that does not show the code is wrong after the next change, and nobody sees it.

Test: Review. `spezi check` finds an element path that does not exist.
