---
id: "003575"
title: No permission key gives a right in all teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "000450"
  - "001066"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# No permission key gives a right in all teams

The catalogue must hold no key that gives by itself a right in each team. The keys `todo.read_all`, `todo.all`, `meeting.view_all`, `meeting.edit_all`, `gremium.view_all` and `team.view_all` must not exist. A person must get a right in each team only through a permission of the scope `team` in a role of the root team (spec 003538). The table shows the permission that gives what an old key gave:

| Old key | Permission in a role of the root team |
| --- | --- |
| `gremium.view_all`, `team.view_all` | `team.view` |
| `meeting.view_all` | `team.meeting.view` |
| `meeting.edit_all` | `team.meeting.view` and `team.meeting.edit` |
| `todo.read_all` | `team.board.view` |
| `todo.all` | `team.board.view` and `team.board.edit` |

A person who holds a permission in a team only through a role of the root team must not be a member of that team (spec 003519). Such a permission must not reach a personal board.

Reason: A permission of the scope `team` in a role of the root team acts in each team. A second key for "all teams" says the same thing twice and needs a second check in each read.

Test: A unit test finds no key that ends in `_all` among the keys of the scope `team` and none of the six old keys in the catalogue. An integration test gives a role of the root team `team.board.view` and reads the board of two teams as its holder. The holder is in the member list of neither team and gets 404 for a personal board of a different person.
