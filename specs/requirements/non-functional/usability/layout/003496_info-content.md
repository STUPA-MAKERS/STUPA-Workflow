---
id: "003496"
title: The menu Info shows the copyright line and the legal links of the branding
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
replaces:
  - "000199"
implementation:
  - frontend/src/app/layout/shell.component.ts
  - frontend/src/app/layout/public-header/public-header.component.ts
scope:
  - frontend/src/app/layout
---

# The menu Info shows the copyright line and the legal links of the branding

No page of the app shows a footer (spec github.com/STUPA-MAKERS/ui-kit:003490). The menu "Info" (spec github.com/STUPA-MAKERS/ui-kit:003491) must show the copyright line of the branding and the legal links of the branding. Without a copyright line it shows the built-in line, and without legal links it shows the built-in pair Impressum and Datenschutz, as the footer did.

Reason: The footer is gone, and its content must stay one click away on every page.

Test: A unit test of the menu checks the copyright line and the links of the branding, and the built-in line and links without a branding.
