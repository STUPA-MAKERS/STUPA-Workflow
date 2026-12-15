---
id: "003600"
title: "Arbeitszeit has a feature switch"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Arbeitszeit has a feature switch

The page /admin/features must have a switch `staff` with the name "Arbeitszeit". The switch must be off until an admin switches it on.

While `staff` is off, every route of the feature must answer 404 `feature_disabled`. The platform must show no element of the feature: the page "Arbeitszeit" and its entry in the navigation, the absences in the Kalender, the two assignments on the page /admin/documents (spec 003623) and the MCP tools of the feature. The stored data must stay. When the switch goes on again, each element must show as before.

Reason: A student government without employees must not see the feature. The data of employees is personal data, so the feature starts off.

Test: A backend unit test finds each route of the feature in the feature `staff`. An integration test switches `staff` off and gets `feature_disabled` from the own month. A frontend unit test finds the switch on the page of the features.
