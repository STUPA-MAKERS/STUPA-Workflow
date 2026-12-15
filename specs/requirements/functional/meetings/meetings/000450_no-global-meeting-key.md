---
id: "000450"
title: No global key manages meetings
kind: functional
status: replaced
replaced_by:
  - "003575"
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/livevote/service/permissions.py
  - backend/app/shared/permissions.py
scope:
  - backend/app/modules/livevote
---

# No global key manages meetings

There must be no global meeting permission except `meeting.view_all`, which only reads, `meeting.delete_finalized`, which deletes a meeting with a final protocol, and `meeting.edit_all`, which creates meetings and edits their settings and agenda items (spec 003318).
