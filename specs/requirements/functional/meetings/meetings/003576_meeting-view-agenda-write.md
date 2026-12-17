---
id: "003576"
title: team.meeting.view reads and team.meeting.edit prepares the meetings of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
replaces:
  - "003318"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/livevote
  - frontend/src/app/features/meetings
---

# team.meeting.view reads and team.meeting.edit prepares the meetings of a team

A person with `team.meeting.view` in a team must be able to read each meeting of the team: the list, the detail, the agenda, the protocol and the results of the votes. A person with `team.meeting.edit` in a team must be able to make a meeting of the team and to change these parts of each meeting of the team:

- all settings of the meeting: the title, the date, the times, the place, the form, the kind, the first meeting of a repeat, the protokollant, the public participation and the guest mode,
- the agenda items: add, remove and move one, and change its title, its text, its mark "nicht öffentlich" and its duration.

The windows of the agenda (spec 000098) and of a closed meeting (spec 000982) apply. In a live meeting with a protokollant only the protokollant writes the text of an agenda item. `team.meeting.edit` must not start or close a meeting, set the current agenda item or the done mark, manage the votes or the attendance, admit guests, finalize the protocol or delete a meeting. These stay with `team.meeting.run`, `team.vote.run` and `team.protocol.finalize` (spec 000345).

Reason: The person who prepares the meetings is not always the person who runs them. A central office that prepares the meetings of all teams gets `team.meeting.edit` in a role of the root team and needs no role in each team.

Test: An integration test in which a person with only `team.meeting.view` in a team reads a meeting and gets 403 for a new agenda item. A person with `team.meeting.edit` makes a meeting, changes its settings, adds, renames, moves and removes an agenda item, and gets 403 for the start of the meeting and for the done mark. Both persons get 404 for a meeting of a different team.
