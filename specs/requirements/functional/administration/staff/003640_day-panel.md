---
id: "003640"
title: "The panel of Woche and Monat shows the clock, the chosen day and the sums of the month"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The panel of Woche and Monat shows the clock, the chosen day and the sums of the month

On the levels `Woche` and `Monat`, the panel must show these blocks from top to bottom:

| Block | Content |
| --- | --- |
| Clock | For the own data only: the state of the clock with the time of the begin, and the action to clock in or to clock out (spec 003606) |
| Chosen day | The date as the heading, each time entry with begin, end and break, each absence of the day, the SOLL, and each mark of the day with its text from the settings when it has one (spec 003609) |
| Month | The IST, the SOLL, the difference and the time credit of the month of the chosen day |
| State | The state of that month, and the close of (spec 003642) |

While the month of the chosen day is the month of today, the SOLL and the difference of the block Month must count the days before today only. An entry of the chosen day must open its dialog on a press (spec 003645). A signed-off month with a month record must show a link that opens the record (spec 003625).

The panel must show no text of the code besides labels and state names. On a phone, the panel must stand below the grid in the same order.

Reason: The grid shows the month, and the panel shows the one day and the sums that a person acts on. A SOLL of days to come would show a false minus in the running month.

Test: A frontend unit test chooses a day with two entries and finds both in the panel with the SOLL. On 18 December it finds the SOLL of 1 to 17 December in the block Month. With a chosen person, the panel has no clock.
