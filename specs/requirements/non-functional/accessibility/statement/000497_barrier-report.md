---
id: "000497"
title: A user can report a barrier as a ticket
kind: non-functional
status: replaced
owner: frederikbeimgraben
updated: 2026-12-02
replaced_by:
  - "003281"
scope:
  - frontend/src/app/
  - frontend/vendor/ui-kit
  - backend/app/modules/tickets
---

# A user can report a barrier as a ticket

The help ticket form must have the kind `barrier`. The form must work without a login. The statement page must link to this form. In the framework shell, the entry "Barriere melden" of the accessibility menu (spec github.com/STUPA-MAKERS/ui-kit:002292) must open this form.

Reason: The law requires a feedback route. The help tickets already give one, so a new channel is not necessary.
