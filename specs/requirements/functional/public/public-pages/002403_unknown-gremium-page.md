---
id: "002403"
title: An unknown team page shows that it has no protocols
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - frontend/src/app/features/public-protocols
scope:
  - frontend/src/app/features/public-protocols
---

# An unknown team page shows that it has no protocols

When the id of `/protocols?team=<id>` or `/decisions?team=<id>` names no public team with a public protocol, the page must show the empty state with a link to the list of teams. The page must not tell if a team with that id exists.

Reason: A team that does not publish its protocols is not public, so the page must not show it.

Test: A frontend unit test opens `/protocols?team=<unknown id>` and finds the empty state and the link to `/protocols`.
