---
id: "003491"
title: The menu Info holds the copyright line and the legal links
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - shell
---

# The menu Info holds the copyright line and the legal links

The button group of the public header must have the button "Info" between "Hilfe" and "Anmelden". The button must open the menu "Info". The menu must show the copyright line and the legal links of the framework config. The rail and "Mehr" must not have an entry "Info".

Reason: The footer is gone (spec 003490), and its content must stay one click away on every public screen. A person with a login does not need it in the rail.

Test: A unit test of the shell checks the button in the public header, the content of the menu, and that the rail and "Mehr" have no entry "Info".
