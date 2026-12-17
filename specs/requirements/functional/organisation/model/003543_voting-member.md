---
id: "003543"
title: A voting member holds team.vote.cast in the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A voting member holds team.vote.cast in the team

A voting member of a team is a person who holds `team.vote.cast` in the team on that day (spec 003706). In a team with `meetings` on, the number of members, the eligible count of the quorum and a message to the whole team must count only the voting members. In a team with `meetings` off, they must count each member (spec 003519).

Reason: A substitute is a member of the team but has no own seat. A count with the substitutes makes the quorum harder to reach and sends mails of the Gremium to persons without a seat. A team without meetings has no votes, so each member counts there.

Test: An integration test makes a team with `meetings` on, two voting members and one substitute. The number of members is 2, the eligible count of a vote is 2, and a message to the team has 2 recipients. With `meetings` off, the number of members is 3.
