---
id: "001280"
title: The Teams list shows its skeleton until the logos have loaded
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "frontend/src/app/features/teams/teams-page/teams.component.spec.ts:TeamsComponent"
  - "frontend/src/app/shared/util/preload-images.spec.ts:preloadImages"
implementation:
  - frontend/src/app/features/teams/teams-page/teams.component.ts
  - frontend/src/app/shared/util/preload-images.ts
scope:
  - frontend/src/app/features/teams/teams-page/
  - frontend/src/app/shared/util/preload-images.ts
---

# The Teams list shows its skeleton until the logos have loaded

The list of the page Teams must give the logos of the teams as the images of its rows (spec github.com/STUPA-MAKERS/ui-kit:002288).

Reason: The logos are the images that make the list flicker.

Test: A unit test of the list checks that a list without a logo does not wait.
