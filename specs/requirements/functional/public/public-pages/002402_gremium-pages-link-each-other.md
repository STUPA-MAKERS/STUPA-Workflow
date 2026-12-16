---
id: "002402"
title: The protocols page and the decisions page do not link each other
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/public-protocols
scope:
  - frontend/src/app/features/public-protocols
---

# The protocols page and the decisions page do not link each other

The protocols page of a team must not have a button to the decisions page, and the decisions page must not have a button to the protocols page. The crumb trail must name the team: "Start › Protokolle › <Team>" and "Start › Beschlüsse › <Team>". A reader opens the decisions from the start page (spec 003521).

Reason: The page head stays free of actions that do not act on the page.

Test: A frontend unit test finds no link to `/decisions?team=<id>` on `/protocols?team=<id>` and no link to `/protocols?team=<id>` on `/decisions?team=<id>`.
