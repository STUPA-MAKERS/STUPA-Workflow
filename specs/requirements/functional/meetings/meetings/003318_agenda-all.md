---
id: "003318"
title: A global right edits the agenda items of every meeting
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-08
implementation:
  - backend/app/modules/meetings/rules.py
  - backend/app/modules/livevote/router.py
  - backend/app/shared/permissions.py
  - frontend/src/app/features/meetings/meeting-session.service.ts
scope:
  - backend/app/modules/meetings
  - backend/app/modules/livevote
  - backend/app/shared
  - frontend/src/app/features/meetings
---

# A global right edits the agenda items of every meeting

The global permission `meeting.agenda_all` must let its holder change the agenda items of every meeting of every Gremium as the meeting lead does: add, remove and move an agenda item, and change its title, its text, its mark "nicht öffentlich" and its duration. The windows of the agenda (spec 000098) and of a closed meeting (spec 000982) apply, and in a live meeting with a protokollant only the protokollant writes the text of an agenda item.

The permission must include the read of every meeting, as `meeting.view_all` does. It must not give the meeting status, the current agenda item, the done mark, the votes, the attendance, the settings of the meeting or the finalization of the protocol. These stay with the rights of the Gremium (spec 000345). The OAuth scope `meetings:write` must carry it. No seeded role but the admin holds it.

Reason: A person who prepares the agendas of all Gremien, for example the office of a student government, needs no role in each Gremium. The right covers the agenda items only, so the holder never runs a meeting of another Gremium.

Test: An integration test in which a person with `meeting.agenda_all` and no role in the Gremium reads a meeting, adds, renames, moves and removes an agenda item and writes its text, and gets 403 for the meeting status and the done mark. A frontend unit test in which the agenda of a meeting shows the edit controls for the flag `canEditAgenda`.
