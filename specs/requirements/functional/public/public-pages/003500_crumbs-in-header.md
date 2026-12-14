---
id: "003500"
title: The public header shows the crumbs as a path button group
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation:
  - frontend/src/app/layout/public-header/public-header.component.html
scope:
  - frontend/src/app/layout/public-header
---

# The public header shows the crumbs as a path button group

On a desktop, the public header must show the crumbs of the page directly after the logo (spec github.com/STUPA-MAKERS/ui-kit:003492), as a button group of the kit with the variant `path` (spec github.com/STUPA-MAKERS/ui-kit:003501). Each level is one segment and links its page; the segment of the current page is selected. A page without crumbs of its own shows "Start" and its title; the start page shows only "Start". On a phone the header shows no crumbs.

Reason: The path looks like the other buttons of the header, and every public page shows where it is.

Test: `public-header.component.spec.ts` checks the segments of a page with crumbs, of a page without crumbs and of the start page, the selected last segment, and no crumbs on a phone.
