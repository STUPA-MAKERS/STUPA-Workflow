---
id: "001082"
title: A button that opens a file says Öffnen
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
implementation: null
scope:
  - src/lib
---

# A button that opens a file says Öffnen

A button or link that opens a file in the viewer (spec 001080) must say "öffnen" and not "herunterladen", for example "PDF öffnen" and "Als PDF öffnen". It must show the icon `file`.
A button that downloads a format that the viewer cannot show keeps "herunterladen" or "exportieren" and the icon `download`. The download button in the top bar of the viewer keeps the icon `download`.

Reason: The label must say what the click does. A screen reader user and a sighted user expect a download from "herunterladen".

Test: The i18n parity test, and a review of the labels of (spec 001080).
