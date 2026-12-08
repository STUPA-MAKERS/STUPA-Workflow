---
id: "003301"
title: The platform publishes the public key of its documents
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The platform publishes the public key of its documents

`GET /.well-known/document-key` must answer the Ed25519 public key of `DOCUMENT_SIGNING_KEY` (spec 003299) without a login, as JSON `{"name": <DOCUMENT_SIGNING_KEY_NAME>, "algorithm": "Ed25519", "key": <32 bytes in Base64>}`. The answer must never hold the private key.

Reason: The operator of the document service puts this key with its name into the key list (`--keys`) of the service (spec github.com/STUPA-MAKERS/templates:000041). Each other reader can check a signature too.

Test: A unit test reads the address, derives the private key from nothing in the answer, and checks a signature of the platform with the answered key.
