---
id: "003626"
title: "The Kalender shows an approved absence as \"abwesend\""
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The Kalender shows an approved absence as "abwesend"

The Kalender must show each approved absence of each employee to a holder of `staff.view_absences` and to the employee, as an all-day entry with the name of the employee and the text "abwesend" from the catalog of the UI texts. The entry must not show the kind. The entry must not be in a personal feed of another person and not in the public calendar. This adds a sixth kind of entry to (spec 000711).

Reason: The colleagues must know who is absent, but not why.

Test: A backend unit test reads the Kalender as a holder of `staff.view_absences` and finds the absence without its kind. Without the right, it finds no entry.
