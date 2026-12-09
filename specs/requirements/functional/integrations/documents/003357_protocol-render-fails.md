---
id: "003357"
title: A protocol stays a draft when its render fails
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
---

# A protocol stays a draft when its render fails

If one of the two renders of a finalize (spec 003352) fails (spec 003327, 003356), the protocol must go back to the state `draft`. The platform must then store no version for either of the two documents. The page of the protocol must show the code of the error.

Reason: The platform sends and publishes a final protocol with its PDF. A final protocol without a PDF, or with only one of its two PDFs, would need rules for the mail and for the public page.

Test: An integration test with a stub that answers the first render and fails the second finalizes a protocol. It reads the state `draft` and finds no version of the two documents.
