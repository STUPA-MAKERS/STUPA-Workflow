---
id: "003637"
title: "The level Monat shows the sums of each day and the absences as bands"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The level Monat shows the sums of each day and the absences as bands

The level `Monat` must show the month grid of the ui-kit with one cell per day. A cell of a day with a SOLL or with a time entry must show the day summary (spec github.com/STUPA-MAKERS/ui-kit:003650): the IST as the value, a bar of the IST against the SOLL, the SOLL, the difference and the icon of each mark of the day (spec 003609). A day with an open entry (spec 003606) must show the begin of that entry as the value. A day after today must show only its SOLL.

A free day (spec 003608) must show its name in its cell. A day with SOLL 0 must have the second surface.

Each absence that is requested or approved must be a band across its days (spec github.com/STUPA-MAKERS/ui-kit:003651), also an absence of one day. The band must name the kind, or the UI text for absent when the person must not read the kind (spec 003602). A requested absence must have the dashed look and must name its state. The tone of a band must come from the effect of its kind (spec 003610): `vacation` accent, `time_off` warn, each other effect neutral. A rejected, withdrawn or cancelled absence must have no band.

Below the grid, the page must show a legend with each kind that the shown span uses, the requested look and the look of a day without SOLL.

A press on a day must choose it. On a phone, the level must show the compact month grid (spec github.com/STUPA-MAKERS/ui-kit:003652).

Reason: One look at the month shows where time is missing and where a person is absent. The code knows only the effects, so the tone comes from the effect and not from a name of a kind.

Test: A frontend unit test gives the page a month with a day of 8:30 against a SOLL of 8:00 and finds the value, the bar and the difference in the cell. A requested absence of four days is one dashed band. A free day shows its name.
