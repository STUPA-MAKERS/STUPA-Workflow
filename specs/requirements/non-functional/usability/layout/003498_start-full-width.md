---
id: "003498"
title: The start page uses the full width
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation:
  - frontend/src/app/pages/home.component.scss
scope:
  - frontend/src/app/pages
---

# The start page uses the full width

The start page must use the full width of the content area, with the gutters of the signed-in pages. The content stands in the middle of the window height. The welcome title is larger than a page title and centred (spec github.com/STUPA-MAKERS/ui-kit:003493). The tiles stand in one row and share the width; on a narrow window they wrap. The list "Zuletzt veröffentlicht" stands below the tiles in the full width.

Reason: The start page must look like the other public pages.

Test: A style test of the start page checks the full width, the centred welcome title and the content in the middle of the window height.
