---
id: "000916"
title: The next protocol lists the Umlaufverfahren
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-11-15
replaced_by:
  - "000949"
scope:
  - backend/app/modules/protocol
  - backend/app/modules/voting
---

# The next protocol lists the Umlaufverfahren

The protocol of a meeting must list each circular vote (spec 000914) of the Gremium that closed after the meeting before. Each entry must show the question, the result and the counts.

Reason: The Geschäftsordnung asks the protocol of the next Sitzung to hold the Beschluss and its result.

Test: An integration test of the protocol assembly with a closed circular vote.
