---
id: "003557"
title: The holder query answers today without inactive accounts and the past with them
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The holder query answers today without inactive accounts and the past with them

For today or a later date, the holder query (spec 003706) must leave out each account that is not active or that is merged. Each decision of today must use this answer: a right, a recipient of a mail, a candidate, the quorum. For a date before today, the holder query must answer each person who held the role on that date, also an account that is not active or that is merged today. The history and the signatures of documents and protocols must use this answer. "Today" is the day in the time zone of the setting `local_timezone`.

Reason: A mail must not go to a deactivated account, and such an account must not count for a quorum. A former Vorsitz who left the organisation still signed the protocol of last year.

Test: An integration test deactivates an account with a running membership. The account is no address of the recipient `role` and has no permission. The holders of the role on a date before the deactivation hold the account.
