---
id: "003499"
title: Anmelden shows two tiles side by side
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - frontend/src/app/pages/login/login.component.html
  - frontend/src/app/pages/login/login.component.scss
scope:
  - frontend/src/app/pages/login
---

# Anmelden shows two tiles side by side

The page `/login` must show its two ways (spec 000589) as two tiles of the same height side by side: the account login on the left, the e-mail link on the right. The whole left tile must be one link: a click anywhere on it starts the account login. The right tile is not a link: it keeps the e-mail field, ALTCHA and the button "Link senden". Above the width of a phone, the tiles stand in the vertical centre of the page. On a phone the tiles stand one above the other at the end of the page, the account login first, and the title stands centred in the free room above them, at the size of the welcome title of the start page (spec github.com/STUPA-MAKERS/ui-kit:003493).

Reason: Both ways are visible at a glance, and the account login is one click.

Test: `login.component.spec.ts`: a click on the left tile starts the account login, and the right tile has the e-mail form; a style test expects the tiles centred in the height of the page, and on a phone the title centred above the tiles.
