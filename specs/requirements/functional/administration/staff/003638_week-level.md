---
id: "003638"
title: "The level Woche shows the time entries in an hour grid"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The level Woche shows the time entries in an hour grid

The level `Woche` must show the week view of the ui-kit: seven columns from Monday to Sunday with the hours from top to bottom. Each time entry must be a block from its begin to its end in the column of the day of its begin. An open entry must end at the time of now. An absence and the name of a free day must be in the row above the hours, with the look of (spec 003637).

Below each column, the view must show the IST, the SOLL and the difference of the day (spec github.com/STUPA-MAKERS/ui-kit:003653). The head of a column must show the icon of each mark of the day (spec 003609).

A press on a block must open the dialog of that entry (spec 003645) for a person who can change it. A press on the head of a day must choose the day. On a phone, the level must show the same hour grid.

Reason: Only an hour grid shows when a person worked and where two entries leave a gap.

Test: A frontend unit test gives the page two entries on one day and finds two blocks in that column and the three sums below it. A press on a block opens the dialog with the values of the entry.
