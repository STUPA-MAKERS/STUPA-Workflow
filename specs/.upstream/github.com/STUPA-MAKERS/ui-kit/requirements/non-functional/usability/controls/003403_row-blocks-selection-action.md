---
id: "003403"
title: A selected row can disable an action of the selection bar
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - screens/src/list-detail-screen
scope:
  - src/lib
  - screens/src
---

# A selected row can disable an action of the selection bar

A row of a list with a multiple selection (spec 001811) can name actions of the selection bar that it blocks (`ListRow.blocks`). While the selection holds a row that blocks an action, the button of that action must be disabled. The other actions stay enabled.

Reason: The app can forbid an action for one row, such as the delete of a document that the person cannot delete. A disabled button says this before the action starts.

Test: A unit test of the list/detail screen selects a row that blocks `delete` and finds the delete button disabled and the other button enabled. Without that row in the selection, both buttons are enabled.
