---
id: "000578"
title: The offline bar shows when the server is unreachable
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - src/lib
---

# The offline bar shows when the server is unreachable

When the server cannot be reached while the browser has network, the app must show the offline bar of (spec 002153) with the text "Server nicht erreichbar". The bar must go when the server answers again. The app names in a spec of its own how it checks the server.

Reason: During a deploy, the API container restarts and the reverse proxy answers 502 or 503. The browser still has network, so `navigator.onLine` stays true and the offline bar did not show.

Test: Review.
