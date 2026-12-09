---
id: "003341"
title: A document form has signature fields
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# A document form has signature fields

In the editor of a document form, an admin must be able to add, change, move and remove signature fields (rule 000053 of STUPA-MAKERS/templates). Each signature field must have a role text and an optional statement. A form without a signature field must make a document without signature fields.

Reason: Only the installation knows who signs a paper and what the person confirms. The name of the signer differs per document, so the person who makes the document types it (spec 003344).

Test: A backend unit test stores a form with two signature fields and builds a dataset. It reads two entries in `data.signatures` with their roles. A form without them gives no key `signatures`.
