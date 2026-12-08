---
id: "003306"
title: The platform makes a signed PDF through the service
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The platform makes a signed PDF through the service

To make a document, the platform must write the dataset (spec github.com/STUPA-MAKERS/templates:000029) with `uri` = the address of the document on the platform (`<public address>/documents/<number>`), the type and edition, the correspondent and `data`. It must sign the bytes of `data` in the canonical form of RFC 8785 with `DOCUMENT_SIGNING_KEY` and write the signature with `algorithm` `Ed25519` and `key` = `DOCUMENT_SIGNING_KEY_NAME`. It must send the dataset to `POST /documents` and store the PDF of the answer in the object storage. A 422 of the service must show its `errors` on the fields of the form.

Reason: The printed document leads back to its own row, and each reader can check that the platform made its content.

Test: A unit test signs a dataset and checks the signature with the public key; an integration test with a stub service stores the PDF and maps a 422 error to its field.
