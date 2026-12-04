---
id: "000080"
title: Components are standalone with own files
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - src/lib
  - shell
  - views
---

# Components are standalone with own files

A component of the kit must be standalone, must use signals, and must have its template and styles in separate `.html` and `.scss` files.

A component of an app has no stylesheet of its own (spec 002205).
