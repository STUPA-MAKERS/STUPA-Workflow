---
id: "003907"
title: "The free days are a list page of the administration"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The free days are a list page of the administration

The page `/admin/free-days` must be the list of the free days (spec 003608) for a holder of `org.admin.staff.manage`. The page must have the layout of the other list pages of the administration and must hold nothing but the free days: the choice of the year, the region that fills the list, and one row per free day of the chosen year with the date, the name and the mark for a half day. The page must have the action that adds a free day. An add and a change must open as a dialog. The page must be a screen of the ui-kit and must show no count. Each route of the free days must answer 404 to a person without `org.admin.staff.manage`.

Reason: The list of the free days grows with each year, so it has a page of its own (spec 003905). The region belongs to this list, because it only fills it (spec 003608).

Test: A frontend unit test opens `/admin/free-days` as a holder of `org.admin.staff.manage` and finds the region, the year and one row per free day of that year. It changes the year and finds the rows of the new year.
