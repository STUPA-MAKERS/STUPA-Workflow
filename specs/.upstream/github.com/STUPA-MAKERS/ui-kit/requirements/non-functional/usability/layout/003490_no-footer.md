---
id: "003490"
title: The shell shows no footer
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
replaces:
  - "002291"
implementation: null
scope:
  - shell
---

# The shell shows no footer

The shell must not show a footer on any screen, in the public frame and in the rail frame. The copyright line and the legal links stand in the menu "Info" (spec 003491).

Reason: A footer takes room that a screen needs, and a screen that is one window high has no end where a footer can stand.

Test: A unit test of the shell checks that no frame shows a footer.
