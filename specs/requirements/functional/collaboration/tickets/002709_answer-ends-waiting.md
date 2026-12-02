---
id: "002709"
title: An answer of the sender ends Wartet auf Antwort
kind: functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-02
scope:
  - backend/app/modules/tickets
  - frontend/src/app/pages/tickets
---

# An answer of the sender ends Wartet auf Antwort

A message of the sender on a ticket with the status `Wartet auf Antwort` must set the status `In Bearbeitung` and write a status event without a person.

Reason: The team must see without a look into each ticket that the answer is there.

Test: A unit test adds a sender message to a waiting ticket and expects `In Bearbeitung`.
