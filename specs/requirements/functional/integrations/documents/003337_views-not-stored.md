---
id: "003337"
title: A PDF that is no document is not stored
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A PDF that is no document is not stored

The platform must not store these PDFs as a document or as a version: the Antrag PDF for a reader with a limited view (spec 003347), the draft of a protocol with a watermark (spec 000925), and an Anlage that the platform renders as a part of a protocol (spec 000884). The dataset of such a PDF must have `uri` = the address of its element on the platform. Its `metadata` must have `t` and `r` of the document type of its element and no `d` (spec 003328). The platform must sign it as each other dataset (spec 003306).

Reason: A stored document has one content and one read rule. These three PDFs are a view for one reader, a state that is not final, or a part of a different document. Without `d`, an upload of such a PDF names no document, and the platform refuses it (spec 003330).

Test: An integration test opens the Antrag PDF as an observer and sends the draft of a protocol. It finds no new document and no new version. The sent datasets have the address of the element in `uri` and no `d` in `metadata`.
