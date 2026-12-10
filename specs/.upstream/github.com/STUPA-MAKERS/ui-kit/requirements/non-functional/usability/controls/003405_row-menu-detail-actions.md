---
id: "003405"
title: A list row has a ⋮ menu with the actions of its detail
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - src/lib
---

# A list row has a ⋮ menu with the actions of its detail

A row of a list that opens a detail must have a ⋮ menu (spec 001920) when its detail has an action for the row menu. Such an action acts on the whole element and needs no open detail. Examples are Löschen, Herunterladen, a step of the status and "… anlegen". These actions of the detail must not be in the row menu:

- an action that opens the element (spec 001981);
- Bearbeiten, and each other action that changes the fields of the element in a form;
- a switch of a panel, a tab or a view of the detail;
- an action on a part of the element, such as a version, a position or a file.

The row and the detail must take their actions from one function of the element. So an entry has the label, the icon, the kind, the order and the confirm question of the detail action. It shows under the same condition as in the detail. When the list data lacks a right that the condition needs, the list must get that right as a field.

A row without an entry shows no ⋮ (spec 001981). While the multiple selection is on, no row shows a ⋮ (spec 001811). After an action from a row, the list must show the new state. An open detail of that element must load again or close.

The spec of each list names the entries of its rows.

Reason: The owner wants the actions of an element on its row, as in the lists that have a row menu already. One function for the row and the detail keeps the two the same. The Buchungen showed that two copies drift apart.

Test: The unit test of each list compares the entries of a row with the actions of its detail. It does so for a person with the rights and for a person without them.
