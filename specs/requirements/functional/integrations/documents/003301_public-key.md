---
id: "003301"
title: The platform publishes the public key of its documents
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/
  - deploy/
---

# The platform publishes the public key of its documents

`GET /.well-known/document-key` must answer the Ed25519 public key of `DOCUMENT_SIGNING_KEY` (spec 003299) without a login. The answer must be the JSON object `{"name": <DOCUMENT_SIGNING_KEY_NAME>, "algorithm": "Ed25519", "key": <32 bytes in Base64>, "pq": {"algorithm": "ML-DSA-65", "key": <1952 bytes in Base64>}}`. The object `pq` holds the public ML-DSA-65 key (spec 003721). The answer must not hold the private key. While the documents are not configured, the address must answer 404. The web server of the stack must pass this address to the API.

Reason: The operator of the document service puts this key with its name into the key list of the service (rule 000041 of STUPA-MAKERS/templates). The operator puts the key of `pq` into the post-quantum key list of the service. Each other reader can examine a signature too. A reader that does not know `pq` ignores it.

Test: A unit test reads the address, finds no private key in the answer, and examines a signature of the platform with the answered key. It examines the `pq_signature` of a dataset with the key of `pq`. A test of the web server configuration finds the address in the routes to the API.
