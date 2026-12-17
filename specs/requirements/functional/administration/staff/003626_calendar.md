---
id: "003626"
title: "The Kalender shows an approved absence only as absent"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The Kalender shows an approved absence only as absent

While the features `staff` and `calendar` are on, the Kalender must show each approved absence of each employee to a holder of `org.staff.absence.view`, to a holder of `org.staff.approve`, to a holder of `org.staff.manage` and to the employee, as an all-day entry with the name of the employee and the UI text for absent (spec 003633). The entry must not show the kind or the remark. A half day must show as a full all-day entry. The entry must not be in the calendar feed of a different person and not in the public calendar. The entry must link to no page for a person who is not the employee. The rule of (spec 000711) names this sixth kind of entry.

Reason: The colleagues must know who is absent, but not why.

Test: A backend unit test reads the Kalender as a holder of `org.staff.absence.view` and finds the absence without its kind. Without the key and without the employment, it finds no entry. The feed of a different person does not hold the entry.
