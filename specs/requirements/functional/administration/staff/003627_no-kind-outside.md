---
id: "003627"
title: "No other module shows the kind of an absence"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# No other module shows the kind of an absence

The audit log, the webhooks, the search, the graph, the activity and the subjects of the mails must not show the kind of an absence or the remark. They must name only "Abwesenheit", the employee and the span. The feature must have no webhook event and no search source.

Reason: A sickness is health data (Art. 9 DSGVO). The audit log cannot be deleted and `audit.read` is a wide right.

Test: A backend unit test books a sickness and finds no kind in the audit entry.
