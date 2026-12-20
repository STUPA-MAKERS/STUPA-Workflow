---
id: "003636"
title: "The settings of the feature are one page of the administration with four sections"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-20
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The settings of the feature are one page of the administration with four sections

The administration must have one entry "Personal" and one page `/admin/staff` for a holder of `org.admin.staff.manage`, while the feature is on. The employments have an entry of their own (spec 003646). The page must hold all settings of the feature and no data of an employee, in four sections in this order:

| Section | Content |
| --- | --- |
| Regeln und Grenzen | The limits of the marks (spec 003609) and the time limit of the retention (spec 003628) |
| Hinweistexte | The optional text of each mark (spec 003603, 003609, 003614, 003617) |
| Abwesenheitsarten | The list of the absence kinds with name, effect, the switch for a decision and the switch that turns a kind off (spec 003610) |
| Freie Tage | The region and the list of free days of a year with date, name and the mark for a half day (spec 003608) |

The page must have no sub page and no tab. A kind and a free day must open as a dialog for an add and a change. The page must be a screen of the ui-kit with the layout of the other settings pages of the administration. The headings of the sections must show no count. Each route of the settings must answer 404 to a person without `org.admin.staff.manage`.

Reason: The settings are a setup of the platform, so they belong to the administration and to the area `admin` of the catalogue. One page shows the whole setup of the feature. A person who sets up the feature does not need the data of the employees.

Test: A frontend unit test opens `/admin/staff` as a holder of `org.admin.staff.manage` and finds the four sections in this order and the entry "Personal" in the administration. A backend unit test reads the settings as a holder of only `org.staff.manage` and gets 404.
