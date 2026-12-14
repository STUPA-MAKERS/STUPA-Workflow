---
id: "003507"
title: An assignment of a manual role has a term
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
---

# An assignment of a manual role has a term

An assignment of a role with the source `manual` must have a start date and can have an end date that is not before the start date. A start date in the past is allowed. The assignment must give the role from the start of the start date to the end of the end date in the time zone of the setting `local_timezone`. After its term, an assignment must give no rights, but it must stay as history. A removal of an assignment that started before today must set the end date to yesterday. A removal of an assignment that starts today or later must delete it. The API must answer the holders of a role on a given date. A delete of a role that has an assignment, also one in the history, must get 409.

Reason: The history shows later who held the role on a date, for example for a signature, an audit or a handover.

Test: A unit test resolves the roles of a person on the day before, the first day, the last day and the day after the term. An integration test removes a running assignment and finds it in the history with the end date yesterday. A delete of the role then gets 409.
