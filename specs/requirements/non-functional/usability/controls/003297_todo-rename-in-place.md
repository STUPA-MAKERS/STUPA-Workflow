---
id: "003297"
title: A to-do title and a checklist item are renamed in place
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-07
implementation:
  - frontend/src/app/features/todos/card-detail
scope:
  - frontend/src/app/features/todos/card-detail
---

# A to-do title and a checklist item are renamed in place

`Umbenennen` of a to-do card must turn the title into a field at the same place, in the same size and weight. The field must wrap a long title over several lines and grow with it, and must not cut it. The field must get the focus, with the cursor at the end.

`Enter` and leaving the field must save the title. `Escape` must cancel and show the old title. An empty title must not be saved: leaving the field then shows the old title. The field has no buttons.

The text of a checklist item must be renamed in the same way, in the size of the item text. The field for a new checklist item must wrap and grow in the same way. `Enter` adds the item and keeps the field open, empty, for the next item. Leaving the field adds a text that is not empty and closes the field. `Escape` closes the field. The field has no buttons.

Reason: The kit renames a TOP and an agenda row in place, without buttons. The to-do card had a one-line field below the title bar that cut long titles, did not get the focus and had its own buttons.

Test: A unit test of the card detail checks that `Umbenennen` focuses the field, that `Enter` and a blur save, that `Escape` cancels, and that the same holds for a checklist item.
