---
id: "003493"
title: A public page shows its title only to a screen reader
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "000677"
implementation: null
scope:
  - shell
---

# A public page shows its title only to a screen reader

A public page must not show its title as visible text, on any screen, because the path names the page (003492). The title must stay a heading of level 1 for a screen reader. On a phone the content starts 8 px below the public header. The start page keeps its larger welcome title, centred over its content, on every screen, and its content is centred in the window height. The error pages keep their small title below the status number.

Reason: The path already names the page, and a second name takes room.

Test: A unit test of the public screen checks that the title is a heading of level 1 that is hidden on every width, and a style test of the start page expects its welcome title to be visible and centred.
