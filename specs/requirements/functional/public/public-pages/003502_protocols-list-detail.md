---
id: "003502"
title: The protocols of a Gremium are a list beside the open protocol
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - frontend/src/app/features/public-protocols
  - frontend/src/app/app.routes.ts
---

# The protocols of a Gremium are a list beside the open protocol

On a desktop, the page of a Gremium (`/protocols/<slug>`, spec 002400) and the page of one protocol (`/protocols/<slug>/<id>`) must have the layout of the page "Anträge": the list of the protocols of the Gremium on the left, with the search and the Semester filter, and the open protocol in the detail pane on the right. Each row shows the date block, the day and the title. The row of the open protocol is selected. A click on a row opens its protocol in the pane and changes the URL to `/protocols/<slug>/<id>`. `/protocols/<slug>` opens the newest protocol of the Gremium. An old link `/protocols/<id>` leads to `/protocols/<slug>/<id>` of its protocol. The pane shows the content of the protocol page (spec 000172): the title, the PDF button and the TOPs with their decisions, without crumbs of its own. It shows no attendance, no meeting line under the title, no size of the PDF and no notes on the public version. The PDF keeps the attendance counts. The TOPs start at the same edge as the title. The list and the pane scroll each on their own. On a phone the page shows only the list, and a row opens the protocol as a page of its own with the back arrow to the list.

Reason: A reader picks a protocol and reads it beside the list, as on the signed-in pages.

Test: A frontend unit test opens `/protocols/<slug>` and finds the list and the newest protocol in the pane, clicks a second row and finds its protocol in the pane and `/protocols/<slug>/<id>` in the URL, opens `/protocols/<id>` and lands on `/protocols/<slug>/<id>`, and finds on a phone only the list.
