---
id: "003138"
title: A sub-page in the pane has a back arrow before its title
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "frontend/src/app/layout/breadcrumbs.component.spec.ts:paneBack"
implementation:
  - frontend/src/app/layout/breadcrumbs.component.ts
  - frontend/vendor/ui-kit/src/lib/page-header
scope:
  - frontend/src/app/layout
  - frontend/src/app/pages/admin
  - frontend/vendor/ui-kit/src/lib/page-header
---

# A sub-page in the pane has a back arrow before its title

When the list and the open page sit side by side, a page whose parent is a page of the frame (not the root of the frame) must show a back arrow before its title. The arrow must lead to that parent: a form leads back to "Anträge & Formulare", the roles of a Gremium lead back to "Gremien". Its accessible name must be "Zurück zu" and the title of the parent. A page whose only parent is the root of the frame, and every page outside a frame, must not show the arrow.

Reason: The pane hides the crumb trail, and the way back must not depend on the entry in the list.

Test: A unit test opens a form inside the frame and expects the arrow with the link to the forms list, and expects no arrow outside the frame.
