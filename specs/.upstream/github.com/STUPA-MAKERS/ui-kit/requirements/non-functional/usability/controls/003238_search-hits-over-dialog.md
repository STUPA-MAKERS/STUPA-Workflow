---
id: "003238"
title: The hits of a search field open over the dialog
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation: null
scope:
  - src/lib/autocomplete
---

# The hits of a search field open over the dialog

The hits of a search field with a list below it (`app-autocomplete`) must open on the top layer
at the field: as wide as the field, below it, and above it when the room below is too small. A
dialog, a sheet or a scroll box around the field must not clip the list and must not grow for
it. The list must show up to 14rem of hits and scroll inside for more. It must follow the field
on a scroll and close on a press outside the field and the list.

Reason: In the dialog "Vorgänger verknüpfen" the list of hits sat inside the body of the dialog.
The body is only as tall as the field, so the list showed one and a half hits and the footer
with "Abbrechen" cut the second one.

Test: The spec of `AutocompleteComponent` expects the list as a popover with a place at the
field, and a closed list after a press outside. Screenshot of the dialog "Vorgänger verknüpfen"
with five hits: every hit is in full view over the dialog.
