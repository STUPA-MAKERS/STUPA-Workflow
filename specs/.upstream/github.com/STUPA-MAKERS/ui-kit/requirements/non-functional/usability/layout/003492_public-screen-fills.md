---
id: "003492"
title: A public screen fills the window like a signed-in page
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - shell
  - screens
---

# A public screen fills the window like a signed-in page

A public screen must use the full width of the content area, with the gutters of the signed-in pages and without a width cap. It must be one window high: the header of the frame and the title of the screen stay in place, and only the content below the title scrolls. The content must cut hard at the top edge of its scroll area, without a fade. Above the width of a phone, the crumbs of the screen must stand in the public header, directly after the logo, and not above the title. On a phone they must stand in a bar fixed at the bottom of the window, and the content keeps room for the bar. The path fills the width of the bar: the current segment takes the room that the segments before it leave. When the path does not fit into the width, segments before the current one are hidden, from the second segment on and the first segment last, until the path fits. All hidden segments together show as one segment "…" in their place. That segment links to the page of the last hidden segment and names that page to a screen reader. The current segment always shows its name; a name that is still too long ends with "…".

Reason: The public pages must look and scroll like the signed-in pages.

Test: Unit tests and a jest-axe test of `app-public-screen` at phone, narrow and wide width check the full width, the scroll area, the crumbs in the header and, on a phone, the bar at the bottom with the shortened segments.
