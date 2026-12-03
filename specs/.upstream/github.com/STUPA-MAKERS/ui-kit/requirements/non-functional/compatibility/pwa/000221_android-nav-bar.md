---
id: "000221"
title: The Android navigation bar has the manifest colour
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - src/lib
---

# The Android navigation bar has the manifest colour

On Android, the navigation bar of the installed app takes the `theme_color` of the manifest.
The `theme_color` must be the `surface-3` colour.

The `theme_color` of "Hoher Kontrast" (spec 000605) is black (`#000000`). The kit must link the manifest of the scheme in effect: light, dark (`?scheme=dark`) or "Hoher Kontrast" (`?scheme=contrast`). The app serves these three manifests.

Android copies the colour into the installed app and reads the manifest again about once a day. The navigation bar therefore follows a change of the scheme with that delay, not at once. The app cannot shorten it.

Reason: The navigation bar meets the bottom bar of the app, and a manifest has no variant per colour scheme.

Test: `src/lib/theme/theme.service.spec.ts`.
