---
id: "003502"
title: The protocols of a team are a list beside the open protocol
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - frontend/src/app/features/public-protocols
  - frontend/src/app/app.routes.ts
---

# The protocols of a team are a list beside the open protocol

On a desktop, the page of a team (`/protocols?team=<id>`, spec 002400) and the page of one protocol (`/protocols/<protocol id>?team=<id>`) must have the layout of the page "Anträge": the list of the protocols of the team on the left, with the search and the Semester filter, and the open protocol in the detail pane on the right. Each row shows the date block, the day and the title. The row of the open protocol is selected. A click on a row opens its protocol in the pane and changes the URL to `/protocols/<protocol id>?team=<id>`. `/protocols?team=<id>` opens the newest protocol of the team. A link `/protocols/<protocol id>` without a team leads to `/protocols/<protocol id>?team=<id>` with the team of its protocol. The pane shows the content of the protocol page (spec 000172): the title, the PDF button and the TOPs with their decisions, without crumbs of its own. It shows no attendance, no meeting line under the title, no size of the PDF and no notes on the public version. The TOPs start at the same edge as the title. The list and the pane scroll each on their own. On a phone the page shows only the list, and a row opens the protocol as a page of its own with the back arrow to the list.

Reason: A reader picks a protocol and reads it beside the list, as on the signed-in pages.

Test: A frontend unit test opens `/protocols?team=<id>` and finds the list and the newest protocol in the pane, clicks a second row and finds its protocol in the pane and `/protocols/<protocol id>?team=<id>` in the URL, opens `/protocols/<protocol id>` and lands on `/protocols/<protocol id>?team=<id>`, and finds on a phone only the list.
