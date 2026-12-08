---
id: "003299"
title: The document service and the signing key come from the environment
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The document service and the signing key come from the environment

The platform must read the address of the document service (spec github.com/STUPA-MAKERS/templates:000033) from `DOCUMENT_SERVICE_URL`. It must read the Ed25519 signing key from `DOCUMENT_SIGNING_KEY` as the private seed of 32 bytes in Base64, and the name of the key from `DOCUMENT_SIGNING_KEY_NAME`. A wrong key must stop the start of the API. If one of the three values is missing, the platform must not call a document service: the routes under `/api/documents` must answer 404 `documents_not_configured`, and the platform must show no element of the documents.

Reason: The service and the key differ per installation and the key is a secret. Without them the documents cannot work.

Test: A unit test starts the settings with a seed of 31 bytes and gets an error. An integration test without `DOCUMENT_SERVICE_URL` gets `documents_not_configured` from `GET /api/documents`.
