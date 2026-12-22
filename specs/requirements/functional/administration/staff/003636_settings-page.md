---
id: "003636"
title: "The limits and the hint texts of the feature are one settings page of the administration"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The limits and the hint texts of the feature are one settings page of the administration

The page `/admin/staff-rules` must hold the limits and the hint texts of the feature for a holder of `org.admin.staff.manage`. The page must have the layout of the other settings pages of the administration and must save with the bar of the page. It must hold only fields and no list, under two headings in this order:

| Heading | Fields |
| --- | --- |
| Regeln und Grenzen | The limits of the marks (spec 003609) and the time limit of the retention (spec 003628) |
| Hinweistexte | The optional text of each mark (spec 003603, 003609, 003614, 003617) |

The page must have no sub page and no tab, and it must hold no data of an employee. The page must be a screen of the ui-kit. Each route of these settings must answer 404 to a person without `org.admin.staff.manage`.

Reason: The limits and the texts of the marks are one subject: a text explains the mark that a limit causes. They are fields with a fixed number, so they stay on one page (spec 003905).

Test: A frontend unit test opens `/admin/staff-rules` as a holder of `org.admin.staff.manage` and finds the two headings in this order and no list. A backend unit test reads the settings as a holder of only `org.staff.manage` and gets 404.
