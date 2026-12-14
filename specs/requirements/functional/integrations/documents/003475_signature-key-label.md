---
id: "003475"
title: A signature shows the first 8 characters of its key
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
replaces:
  - "003443"
implementation: null
scope:
  - frontend/src/app/pages/documents
  - backend/app/
---

# A signature shows the first 8 characters of its key

The platform must show a signature with the state `signed` or `valid` and a stored key (spec 003474) as the first 8 characters of the Base64 form of the key, and with no other words. This applies at the head of a document, at a version row and in the check of a file (spec 003476). The label must have the status colour `accent` when the key is the public key of the current `DOCUMENT_SIGNING_KEY` (spec 003301). It must have the colour `neutral` for each other key. A version with the state `valid` and no stored key keeps the words of its state. The states `invalid`, `unknown_key` and `absent` keep their words. The API must give the stored key of a version and of the current version of a document, and whether it is the key of the platform.

Reason: The name of the algorithm told only that a key signed the dataset. A part of the key tells which key signed it. A person can compare it with the start of the key at `/.well-known/document-key`. The colour shows the own platform at a glance with the colours of the design system.

Test: A frontend unit test shows a document whose current version has the state `signed` and the key of the platform. It finds the first 8 characters of the key with the colour `accent` at the head and at the version row, and it does not find "Ed25519". A version with another key shows its 8 characters with the colour `neutral`.
