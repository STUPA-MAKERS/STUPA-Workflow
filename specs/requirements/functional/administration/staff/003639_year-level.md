---
id: "003639"
title: "The level Jahr shows twelve rows of days and opens a month on a press"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The level Jahr shows twelve rows of days and opens a month on a press

The level `Jahr` must show the rows view of the ui-kit (spec github.com/STUPA-MAKERS/ui-kit:003654) with one row per month from January to December and one column per day from 1 to 31. A month with fewer days must leave the last columns empty. Each row must show the absences as bands and the days without SOLL with the looks of (spec 003637), and the state of the month (spec 003619) at its end.

A press on a day must open the level `Monat` of that month with that day chosen. A press on the name of a month must open the level `Monat` of that month.

On a phone, the level must be a list of the months (spec github.com/STUPA-MAKERS/ui-kit:003655): each row must show the month, a narrow strip of its days with the absences in their tone, and the state. A press on a row must open the month. The remaining vacation and the absences of (spec 003641) must stand below the list.

The head of this level must have an action that downloads the file of (spec 003630) for the shown year, for a person who can download it.

Reason: The year shows the vacation and the state of each month at one look. A day in the year is too small for its details, so a press goes to the month.

Test: A frontend unit test opens the level `Jahr`, finds 12 rows and the state at each row end, presses 14 March and finds the level `Monat` with March and the day 14 chosen. At phone width it finds a list of 12 rows.
