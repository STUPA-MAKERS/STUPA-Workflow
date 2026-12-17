---
id: "003627"
title: "No other module shows the kind of an absence"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# No other module shows the kind of an absence

The audit log, the activity, the notifications, the mails and the Kalender must not hold the kind of an absence, its remark or the mark for a certificate. They must name only that an absence exists, the employee and the span. The feature must have no webhook event, no source of the global search, no node and no edge in the graph and no link kind.

Reason: The kind of an absence can be health data (Art. 9 GDPR). The audit log cannot be deleted, and its read is a wide permission.

Test: A backend unit test books an absence of a kind without a decision and finds no kind and no remark in the audit entry. A unit test finds no webhook event, no search source and no link kind of the feature.
