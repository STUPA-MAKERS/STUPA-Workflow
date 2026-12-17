---
id: "003586"
title: The Boards tab has no action that makes a board
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "001061"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
---

# The Boards tab has no action that makes a board

The Boards tab and its board picker must have no action that makes a board or a team. The action `Neues Board` (`New board`) must not exist. A new shared board must come only from a team with `board` on (spec 003585). A person with `org.admin.team.manage` makes this team on the page Teams of the Verwaltung (spec 003599). The permission `todo.create_board` must not exist, and the migration must give no permission in its place (spec 003562).

Reason: A free board is a team (spec 003585), and the owner decided on 2026-12-16 that a team is made only in the Verwaltung (spec 003565). A second place that makes a team needs a second right and a second form.

Test: A frontend test opens the board picker as a person with `org.admin.team.manage` and as a person without it and finds no action `Neues Board`. A backend test makes a team with only `board` on with `org.admin.team.manage` and reads its board, and gets 403 without the permission. A unit test finds no key `todo.create_board` in the catalogue.
