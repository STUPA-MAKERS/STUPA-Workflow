---
id: "000665"
title: The empty detail pane says "Kein … geöffnet"
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation: null
scope:
  - src/lib
---

# The empty detail pane says "Kein … geöffnet"

The detail pane without an item must show an icon and one line of the form "Kein … geöffnet" or "Keine … geöffnet". It must not show a second line. Konto and Verwaltung must not show the line "Wähle links einen Bereich …".

Reason: One word on all pages reads as one app. The second line in Konto and Verwaltung is a helper text (spec 000206).

Test: A unit test of each page with a detail pane expects one line that ends with "geöffnet" and no description.
