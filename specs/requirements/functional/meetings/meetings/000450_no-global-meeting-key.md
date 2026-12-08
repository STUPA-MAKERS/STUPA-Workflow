---
id: "000450"
title: No global key manages meetings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation:
  - backend/app/modules/livevote/service/permissions.py
  - backend/app/shared/permissions.py
scope:
  - backend/app/modules/livevote
---

# No global key manages meetings

There must be no global meeting permission except `meeting.view_all`, which only reads, `meeting.delete_finalized`, which deletes a meeting with a final protocol, and `meeting.agenda_all`, which edits the agenda items (spec 003318).
