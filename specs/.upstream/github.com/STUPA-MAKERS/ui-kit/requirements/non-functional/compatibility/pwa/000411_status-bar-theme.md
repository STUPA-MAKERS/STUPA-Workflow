---
id: "000411"
title: The status bar follows the theme
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
implementation: null
scope:
  - src/lib
---

# The status bar follows the theme

`index.html` must have one `theme-color` per colour scheme. The app must set both to the page background of the chosen theme.

While "Hoher Kontrast" (spec 000605) is on, the app must set both to black (`#000000`), in the light and in the dark theme, because the page of that mode is black. When the mode goes off, the colour of the chosen theme must apply again.

Reason: A status bar in another colour than the page is a coloured band above the app, and in "Hoher Kontrast" it is a fifth colour.

Test: `frontend/vendor/ui-kit/src/lib/theme/theme.service.spec.ts`.
