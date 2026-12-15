---
id: "003507"
title: A membership has a term
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
---

# A membership has a term

Each membership must have a start date and can have an end date. An end date before the start date must get 422. A start date in the past is allowed for a membership by hand. The membership must give the role from the start of the start date to the end of the end date, in the time zone of the setting `local_timezone`. After its term, a membership must give no rights. It must stay as history.

Reason: The history shows later who held the role on a date, for example for a signature, an audit or a handover.

Test: A unit test resolves the roles of a person on the day before, the first day, the last day and the day after the term. An end date before the start date gets 422.
