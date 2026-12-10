---
id: "003352"
title: A protocol has an internal and a public document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
  - backend/app/modules/document_store
---

# A protocol has an internal and a public document

The finalize of a protocol must make two documents with `from` = the protocol (spec 003335): one with the variant `internal` and one with the variant `public`. A new finalize must add a version to each of them (spec 003336). Each place that serves the internal PDF of a final protocol must serve the current version of the document `internal`. The public protocols page (spec 000172) must serve the current version of the document `public`.

Reason: The two PDFs have different readers and different content. One document with two versions would mix them, and a scan would not tell to which one it belongs.

Test: An integration test with a stub service finalizes a protocol two times. It reads two documents, `internal` and `public`, each with two versions. The public page gives the bytes of the current public version. A reader of the public page gets 404 for the internal document.
