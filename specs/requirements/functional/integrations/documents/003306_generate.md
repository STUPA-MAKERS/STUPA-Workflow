---
id: "003306"
title: The platform makes a signed PDF through the service
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/
---

# The platform makes a signed PDF through the service

To make a PDF of a document, the platform must write a dataset (rule 000029 of STUPA-MAKERS/templates) with these values:

| Key | Value |
| --- | --- |
| `format` | The format of the document: `form` or `minutes`. |
| `uri` | `<PUBLIC_BASE_URL>/documents/<UUID of the document>`. |
| `type`, `version` | The ID and the edition of the revision of the version (spec 003373). Both keys are absent for a revision without an ID. |
| `correspondent` | The correspondent of the document (spec 003325, 003329), or `null`. |
| `metadata` | The object of (spec 003328). |
| `data` | The content. |
| `signature` | `algorithm` = `Ed25519`, `key` = `DOCUMENT_SIGNING_KEY_NAME`, `value` = the signature in Base64. |
| `pq_signature` | `algorithm` = `ML-DSA-65`, `key` = `DOCUMENT_SIGNING_KEY_NAME`, `value` = the signature in Base64 (spec 003721). |

The platform must sign the bytes of `data` in the canonical form of RFC 8785 with `DOCUMENT_SIGNING_KEY`. It must send the dataset to `POST /documents` of the service (rule 000033 of STUPA-MAKERS/templates). It must store the PDF of the answer in the object storage as a version of the document (spec 003309).

Reason: The printed document leads back to its own row. The UUID is the fixed key of that row, and the symbol holds the same UUID in `metadata` (spec 003328). Each reader can examine that the platform made its content.

Test: A unit test signs a dataset and examines the signature with the public key. An integration test with a stub service reads the keys of the sent dataset, finds the UUID of the document at the end of `uri` and finds the stored PDF. A document without an ID sends no `type` and no `version`.
