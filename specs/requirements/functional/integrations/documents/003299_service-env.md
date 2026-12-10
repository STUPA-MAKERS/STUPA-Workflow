---
id: "003299"
title: The document service and the signing key come from the environment
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# The document service and the signing key come from the environment

The platform must read the address of the document service from `DOCUMENT_SERVICE_URL`. It must read the Ed25519 signing key from `DOCUMENT_SIGNING_KEY`, as the private seed of 32 bytes in Base64. It must read the name of the key from `DOCUMENT_SIGNING_KEY_NAME`. The three values must be set together. If only one or two of them are set, the API must not start. If the key is not a seed of 32 bytes, the API must not start. The error must name the wrong value. If none of them is set, the documents are not configured.

Reason: The service and the key differ per installation, and the key is a secret. A configuration with a missing value is an error of the operator. It must show at the start and not later as a missing PDF.

Test: A unit test starts the settings with a seed of 31 bytes and gets an error. It starts them with an address and without a key and gets an error. It starts them without the three values and reads "not configured".
