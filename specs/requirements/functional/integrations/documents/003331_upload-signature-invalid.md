---
id: "003331"
title: The platform refuses an upload with a wrong signature
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# The platform refuses an upload with a wrong signature

If the answer of the read (spec 003307) has the signature `invalid`, the platform must answer 422 `document_signature_invalid` and must store nothing. The platform must accept an upload with the signature `valid`, `absent` or `unknown_key`.

Reason: `invalid` says that the content of the dataset in the PDF changed after the platform signed it. Such a file must not become the current PDF of a document. A scan has no signature, and a service without the key of the platform answers `unknown_key`, so these two states are usual.

Test: An integration test uploads a PDF whose stub answer has `invalid` and gets `document_signature_invalid`. It uploads one with `absent` and reads a new version.
