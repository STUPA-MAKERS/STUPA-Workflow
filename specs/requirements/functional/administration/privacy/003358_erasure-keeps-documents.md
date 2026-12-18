---
id: "003358"
title: An erasure leaves the documents as they are
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-18
implementation: null
scope:
  - backend/app/modules/privacy
  - backend/app/modules/document_store
---

# An erasure leaves the documents as they are

The erasure or the anonymization of an Antrag must not delete a document with `from` = that Antrag. It must not change a version of such a document. The erasure of a person must not delete or change a document that this person made. The erasure must not name a document in its answer, and the privacy page must not show a document.

Reason: A stored PDF can be a signed record with a retention duty. The documents are outside the scope of the erasure, so the platform keeps them as they are.

Test: An integration test anonymizes an Antrag that has a document with two versions. It finds the document with its two versions and their PDFs, without a change.
