---
id: "003636"
title: "The settings of the feature are a page of the administration"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The settings of the feature are a page of the administration

The administration must have the page `/admin/staff` for a holder of `org.admin.staff.manage`, while the feature is on. The page must hold all settings of the feature and no data of an employee: the list of free days and the region (spec 003608), the limits and the optional hint texts of each mark (spec 003603, 003609, 003614, 003617), the absence kinds (spec 003610) and the time limit of the retention (spec 003628). The page must use the layout of the other settings pages of the administration. Each route of the settings must answer 404 to a person without `org.admin.staff.manage`.

Reason: The settings are a setup of the platform, so they belong to the administration and to the area `admin` of the catalogue. A person who sets up the feature does not need the data of the employees.

Test: A frontend unit test opens `/admin/staff` as a holder of `org.admin.staff.manage` and finds the sections. A backend unit test reads the settings as a holder of only `org.staff.manage` and gets 404.
