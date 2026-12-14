---
id: "003503"
title: The decisions of a Gremium are a list beside the open decision
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - frontend/src/app/features/public-protocols
  - frontend/src/app/app.routes.ts
  - backend/app/modules/protocol/public.py
---

# The decisions of a Gremium are a list beside the open decision

On a desktop, the page of a Gremium (`/decisions/<slug>`, spec 002401) must have the layout of the protocols of a Gremium (spec 003502): the list of the decisions on the left, with the search and the Semester filter, and the open decision in the detail pane on the right. Each row shows the date block, the day and the question. The row of the open decision is selected. A click on a row opens the decision in the pane and changes the URL to `/decisions/<slug>/<id>`. `/decisions/<slug>` opens the newest decision. The pane shows the question, the meeting and the day, the result, the counts and the majority rule; an election shows the elected persons. The pane links the protocol of the decision when it has one. On a phone the page shows only the list, and a row opens the decision as a page of its own with the back arrow to the list.

To make this possible, each row of the public decisions must carry the ID of its vote.

Reason: Both pages of a Gremium link each other (spec 002402) and look the same.

Test: A backend test checks the vote ID in each row of the public decisions. A frontend unit test opens `/decisions/<slug>` and finds the newest decision in the pane, clicks a second row and finds it in the pane and its ID in the URL, and finds on a phone only the list.
