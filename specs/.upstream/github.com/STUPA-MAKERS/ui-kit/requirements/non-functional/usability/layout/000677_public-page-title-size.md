---
id: "000677"
title: A public page has a title of 28 px
kind: non-functional
status: replaced
owner: frederikbeimgraben
updated: 2026-11-20
replaced_by:
  - "003493"
scope:
  - shell
---

# A public page has a title of 28 px

The title of a public page must have a font size of 28 px and must stand at the start of the content column. This applies also to the login page. The start page keeps its centred welcome title, and the error pages keep their small title below the status number.

Reason: Antrag stellen, Öffentliche Protokolle and the accessibility statement use 28 px. The login page uses 22 px.

Test: A style test of the login page expects the title to use the same size token as the apply page.
