---
id: "002226"
title: The display settings and the accessibility menu are part of the shell
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - shell
  - src/lib
---

# The display settings and the accessibility menu are part of the shell

The shell must hold the accessibility menu, the display settings (theme, more contrast, very high contrast, less transparency, reduced motion) and their storage in this browser on this device (spec 000594). The shell must not hand the settings to the app, and the app must not store them with the account.
The app must not have an own menu or an own setting for the display.

Reason: The display settings are an accessibility duty of every app, so they must not depend on one app.

Test: A unit test of the shell: the menu exists with the minimal config.
