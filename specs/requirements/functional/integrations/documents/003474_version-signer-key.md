---
id: "003474"
title: A version stores the public key of its signer
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
---

# A version stores the public key of its signer

Each version must store the Ed25519 public key that signed its dataset, as 32 bytes in Base64, and the name of that key. A version that the platform makes (spec 003309) must store the public key of `DOCUMENT_SIGNING_KEY` (spec 003301) and `DOCUMENT_SIGNING_KEY_NAME`. An upload must store `signer.key` and `signer.name` of the answer of `POST /documents/read` (rule 000041 of STUPA-MAKERS/templates). Both values must be NULL when the answer has no `signer` or no `signer.key`. A migration must write the public key and the name of the current `DOCUMENT_SIGNING_KEY` into each version that exists with the state `signed`.

Reason: The label of a signature shows a part of the key (spec 003475). A key that the version stores stays true after a change of the key of the platform.

Test: An integration test makes a document and reads the key of its version: it is the public key of the platform. An upload whose stub answer has `signer` stores its key and name. A migration test finds the key of the platform at an existing version with the state `signed`.
