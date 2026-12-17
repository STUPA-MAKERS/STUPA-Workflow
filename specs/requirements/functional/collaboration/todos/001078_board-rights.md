---
id: "001078"
title: Board rights depend on the board kind and its entries
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-12-15
replaced_by:
  - "003587"
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# Board rights depend on the board kind and its entries

On the board of a team, each member of the team must read and edit the cards, and each manager of the team must manage the board (the role `Verwalten`) (spec 003067). The other entries of the board (spec 003587) must add their roles. A free board must follow its entries (spec 003587). A personal board must be only for its owner, without an admin bypass.

Reason: Every member of a team works on the tasks of the team, and the managers of a team maintain its board.

Test: A backend test edits a card as a member of the team and changes the columns as a manager of the team.
