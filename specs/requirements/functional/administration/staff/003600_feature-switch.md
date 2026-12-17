---
id: "003600"
title: "The feature Personal has a switch that starts off"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The feature Personal has a switch that starts off

The platform must have the feature `staff` with a switch on the page of the features (spec 000756). The name of the feature must be the UI text of (spec 003633). The switch must be off in a new installation and in a configuration that does not name the feature. This is the default of the feature in the sense of (spec 000756).

While the switch is off, each route of the feature must answer 404 `feature_disabled`. The platform must show no part of the feature: the page of (spec 003632) and its entry in the navigation, the settings page of (spec 003636), the absence entries in the Kalender (spec 003626), the two assignments of (spec 003623) and the MCP tools of (spec 003631). The worker must do no job of the feature. The stored data must stay. When the switch goes on again, each part must show as before.

The feature must not need the feature `documents`. While `documents` is off, the feature must make no document: a request has no document, and a sign-off (spec 003620) makes no month record.

Reason: An organisation without employees must not see the feature. The data of employees is personal data, so the feature starts off. An organisation that does not use the documents can still record the working time.

Test: A backend unit test reads a configuration without feature entries and finds `staff` off. A test finds each route of the feature in the feature `staff`. An integration test switches `staff` off and gets `feature_disabled` from the own month. With `documents` off, a sign-off makes no document and answers 200.
