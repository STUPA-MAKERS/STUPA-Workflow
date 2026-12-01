---
id: "001810"
title: A long press selects in every list with a multiple selection
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
implementation: null
scope:
  - src/lib
---

# A long press selects in every list with a multiple selection

Every list that has a multiple selection must start it with a long press on a row (spec (spec 000211)). The long press selects the pressed row. In the selection, a long press toggles the row. The lists are the Anträge, the Buchungen and the Anhänge of an Antrag.

The long press must not open the row, and it must select only the pressed row, also when the selection changes the layout under the finger. A row in the selection has the look of the selected row, in every display mode. A list uses the long press of the kit (`appLongPress`), so the context menu key and Shift+F10 start the selection too. The entry `Mehrere auswählen` and the checkboxes stay as the path with one tap, for a keyboard and for a screen reader (spec 000514).

A person who cannot use the selection gets no long press.

Reason: The long press started the selection in the Buchungen, but not in the Anträge.
