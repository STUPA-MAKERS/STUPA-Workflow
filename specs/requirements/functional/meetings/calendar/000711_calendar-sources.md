---
id: "000711"
title: The Kalender shows six kinds of entries
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/calendar/entries.py
  - frontend/src/app/features/calendar/calendar.util.ts
scope:
  - backend/app/modules/calendar
  - frontend/src/app/features
---

# The Kalender shows six kinds of entries

The Kalender must show the meetings, the cards with a due date, the Events with a start, the Termine, the entries of the external calendars and the approved absences of the employees. Each kind must follow the read rule of its own module, so the Kalender never shows an entry that the list of that module does not show. A done or archived card must not be in the Kalender. An absence must follow the rule of (spec 003626) and not the lists of the feature `staff`: the Kalender shows it to more persons than these lists, but only as absent.

Reason: The Kalender is a second view of data that already has access rules. A separate rule would let the two views differ.

Test: A backend unit test reads the Kalender as a person without a team and finds no meeting and no card of a team board.
