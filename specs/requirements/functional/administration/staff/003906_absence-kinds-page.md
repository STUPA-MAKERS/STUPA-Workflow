---
id: "003906"
title: "The absence kinds are a list page of the administration"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The absence kinds are a list page of the administration

The page `/admin/absence-kinds` must be the list of the absence kinds (spec 003610) for a holder of `org.admin.staff.manage`. The page must have the layout of the other list pages of the administration and must hold nothing but this list: one row per kind with the name, the effect and the marks for a kind with a decision and for a kind that is off. The page must have the action that adds a kind. An add and a change must open as a dialog with the name, the effect, the switch for a decision and the switch that turns the kind off. The page must be a screen of the ui-kit and must show no count. Each route of the absence kinds must answer 404 to a person without `org.admin.staff.manage`.

Reason: The list of the kinds grows, so it has a page of its own (spec 003905).

Test: A frontend unit test opens `/admin/absence-kinds` as a holder of `org.admin.staff.manage` and finds one row per kind and the action that adds a kind. A backend unit test reads the kinds of the settings as a holder of only `org.staff.manage` and gets 404.
