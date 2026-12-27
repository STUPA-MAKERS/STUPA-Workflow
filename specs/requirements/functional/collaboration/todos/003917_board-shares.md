---
id: "003917"
title: A team shares its board with other teams and persons
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
implementation: null
scope:
  - backend/app/modules/todos
  - frontend/src/app/pages/todos
  - frontend/src/app/features/todos
---

# A team shares its board with other teams and persons

A person who can configure the board of a team (spec 003587) must be able to share it with other teams and with single persons. Each share entry must have one of these levels:

| Level | The same rights as |
| --- | --- |
| `Lesen` (EN `Read`) | `team.board.view` |
| `Bearbeiten` (EN `Edit`) | `team.board.view` and `team.board.edit` |
| `Verwalten` (EN `Manage`) | `team.board.view`, `team.board.edit` and `team.board.configure` |

An entry of a team must stand for the members of this team at the time of the read. A person whom several entries and roles cover must get the highest level of them. A share must not make a person a member of the team of the board. The team of the board must not have an entry (409 `own_team_entry`), and a second entry for the same team or person must get 409 `entry_exists`.

The board settings must have the section `Geteilt mit` (EN `Shared with`) with one row for each entry: the name, the level and a button that removes the entry. A search field for teams and persons must add an entry with the level `Bearbeiten`. A personal board must have no share entries.

Reason: The work of a team often needs a person or a team from outside. A membership would put this person on the member list and on the attendance list of the team.

Test: A backend test shares the board of a team with a different team at the level `Lesen`. A member of the other team reads the board and gets 403 `todo_write_required` for a new card. A person who joins the other team later reads the board too, and a person who leaves it gets 404. None of them is in the member list of the team of the board. A frontend test adds a team, changes its level and removes it.
