---
id: "003708"
title: A member needs team.view for the rights that name no permission
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/applications
  - backend/app/modules/budget
  - backend/app/modules/events
---

# A member needs team.view for the rights that name no permission

A rule that gives a read or a write to a member of a team (spec 003519) and names no permission must give it only to a member who holds `team.view` through a role of this team. `team.view` from a role of the root team must not count for a different team. The rule holds for:

- the read of the Anträge in the read scope of the team, with their internal comments (spec 000259, 000890);
- the view of the Kostenstellen of the team (spec 000259, 000890);
- the guard `isInTeam` and the audience of an Antragsart (spec 003450);
- the read and the write of the Events of the team (spec 003026).

A member whose roles of the team do not hold `team.view` must get none of them. The rule must not change the member list, the counts (spec 003543) or the recipients of a message (spec 001852).

Reason: A role can give one small right, for example "Board: Lesen" with only `team.board.view` (spec 003588). Its holder is a member, but must not read the Anträge and the internal comments of the team or change its Events. `team.view` is the permission of a person who belongs to the team.

Test: An integration test gives a person a role of a team with only `team.board.view`. The person reads no Antrag in the read scope of the team and no Kostenstelle of its view, fails `isInTeam`, and gets 404 for an Antragsart of the team and for an Event of the team. With `team.view` in the role, each of them works. With `team.view` only from a role of the root team, the person still gets none of them.
