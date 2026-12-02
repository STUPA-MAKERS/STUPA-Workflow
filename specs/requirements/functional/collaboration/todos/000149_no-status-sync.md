---
id: "000149"
title: No status sync between ticket and card
kind: functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-02
scope:
  - backend/app/modules/todos
  - frontend/src/app/features/todos
  - backend/app/modules/tickets
---

# No status sync between ticket and card

A ticket and its card must not sync their status automatically. When a ticket is done, the platform must ask about the card.
