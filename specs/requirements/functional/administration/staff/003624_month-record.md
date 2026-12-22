---
id: "003624"
title: "The month record lists the days and names two persons"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The month record lists the days and names two persons

The month record must have one row per day with the begin, the end, the break, the IST, the SOLL, the difference and the absence, and the sums of the month: IST, SOLL, difference, time credit and remaining vacation. The row must name the kind of an absence only when the kind needs a decision. Each other absence must show only as absent. The record must have two signature lines: the name of the person who closed the month with the time of the close, and the name of the approver with the time of the sign-off. The platform must write the names and the times. The record must have no field for a signature by hand. The texts of the record must come from the UI texts in the default language of the installation (spec 003633).

Reason: The record is the proof of the month. The platform knows who closed and who signed off, so nobody signs on paper. A holder of the staff data can close a month for an employee, so the record names the person who did it.

Test: A backend unit test builds the dataset of a signed-off month and finds 2 signature lines and one row per day. A month that a holder of `org.staff.manage` closed names that holder in the first line.
