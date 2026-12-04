---
id: "000673"
title: The tabs of a phone detail are packed at the start
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation: null
scope:
  - shell
---

# The tabs of a phone detail are packed at the start

On the phone the tabs of a detail view must stand packed at the start of the tab line, each as wide as its text. They must not be spread over the full width.

Reason: Antrag and Gremium use packed tabs, and the Gremium has five tabs that do not fit when they are spread.

Test: A unit test of the Gremium detail at phone width expects the packed tab variant.
