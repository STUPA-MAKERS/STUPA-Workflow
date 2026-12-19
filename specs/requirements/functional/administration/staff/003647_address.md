---
id: "003647"
title: "The address of the page holds the level, the day and the person"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# The address of the page holds the level, the day and the person

The address of the page must hold the level, the chosen day and the chosen person as query parameters with English names: `view` with `week`, `month` or `year`, `day` with the ISO date and `person` with `all` or the id of an employment. A reload and the back action of the sub page (spec 003646) must show the same level, day and person. An address without parameters must show the level `Monat`, the day of today and the own data.

Reason: A link of a mail (spec 003622) and the back action must land on the same view.

Test: A frontend unit test opens `/staff?view=year&day=2026-03-14` and finds the level `Jahr` of 2026. It changes the level and finds `view=month` in the address.
