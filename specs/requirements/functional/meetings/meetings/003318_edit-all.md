---
id: "003318"
title: A global right edits every meeting
kind: functional
status: replaced
replaced_by:
  - "003576"
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/livevote/test_meeting_edit_all.py:test_edit_all_edits_every_meeting"
  - "backend/tests/integration/modules/livevote/test_meeting_edit_all.py:test_without_edit_all_no_foreign_meeting"
  - "frontend/src/app/features/meetings/agenda-pane/agenda-pane.component.spec.ts:editAll"
implementation:
  - backend/app/modules/meetings/rules.py
  - backend/app/modules/livevote/router.py
  - backend/app/modules/livevote/service/lifecycle.py
  - backend/app/shared/permissions.py
  - frontend/src/app/features/meetings/meeting-session.service.ts
scope:
  - backend/app/modules/meetings
  - backend/app/modules/livevote
  - backend/app/shared
  - frontend/src/app/features/meetings
---

# A global right edits every meeting

The global permission `meeting.edit_all` must let its holder create a meeting in every Gremium and change every meeting of every Gremium as the meeting lead does:

- all settings of the meeting: the title, the date, the times, the place, the form, the kind, the first meeting of a repeat, the protokollant, the public participation and the guest mode,
- the agenda items: add, remove and move one, and change its title, its text, its mark "nicht öffentlich" and its duration.

The windows of the agenda (spec 000098) and of a closed meeting (spec 000982) apply. In a live meeting with a protokollant only the protokollant writes the text of an agenda item.

The permission must include the read of every meeting, as `meeting.view_all` does. It must not start or close a meeting, set the current agenda item or the done mark, manage the votes or the attendance, admit guests, finalize the protocol or delete a meeting. These stay with the rights of the Gremium (spec 000345). The OAuth scope `meetings:write` must carry it. No seeded role but the admin holds it.

Reason: A person who prepares the meetings of all Gremien, for example a central office, needs no role in each Gremium. The right covers the preparation only, so the holder never runs a meeting of another Gremium.

Test: An integration test in which a person with `meeting.edit_all` and no role in the Gremium creates a meeting, changes its settings, adds, renames, moves and removes an agenda item and writes its text, and gets 403 for the start of the meeting and the done mark. A frontend unit test in which the meeting page shows the edit controls for the flag `canEdit`.
