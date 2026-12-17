---
id: "003624"
title: "The month record lists the days and has two signatures"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The month record lists the days and has two signatures

The month record must have per day the begin, the end, the break, the IST, the SOLL, the difference and the absence, and the sums of the month: IST, SOLL, difference, time credit and remaining vacation. A kind with the effect `ist_equals_soll` must show only as "abwesend". The record must have two signatures: the name of the employee with the time of the close, and the name of the approver with the time of the sign-off.

Reason: The record replaces the month sheet of the Excel file. The platform knows who closed and who signed off, so nobody signs on paper.

Test: A backend unit test builds the dataset of a signed-off month and finds 2 signatures and one row per day.
