---
id: "002601"
title: The admin page of the teams opens and shows the team of the link
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "frontend/src/app/pages/admin/committees/gremien.component.spec.ts:AdminGremienComponent"
implementation:
  - frontend/src/app/pages/admin/committees/gremien.component.ts
scope:
  - frontend/src/app/pages/admin/committees
---

# The admin page of the teams opens and shows the team of the link

When the page of the teams of the Verwaltung loads with the query parameter `open=<team id>` and the list holds that team, the page must open the row of that team instead of the first row, and must scroll the row into view. When the list does not hold that team, the page must open the first row, as without the parameter.

Reason: A link to one team from an other page must show that team, not the first team of the list.

Test: A frontend test that `open=<id>` opens that row only and scrolls it into view, and that an unknown id opens the first row.
