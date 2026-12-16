---
id: "003721"
title: The platform signs each dataset also with ML-DSA-65
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/
---

# The platform signs each dataset also with ML-DSA-65

When the documents are configured (spec 003299), the platform must have an ML-DSA-65 key (FIPS 204). The private seed of 32 bytes comes from `DOCUMENT_SIGNING_PQ_KEY` in Base64. Without this variable, the platform must derive the seed from the seed of `DOCUMENT_SIGNING_KEY` with HKDF-SHA256 (RFC 5869):

| Input | Value |
| --- | --- |
| Key material | The 32 bytes of the seed of `DOCUMENT_SIGNING_KEY`. |
| Salt | None. |
| Info | `stupa document-signing ML-DSA-65 v1` in ASCII. |
| Length | 32 bytes. |

If `DOCUMENT_SIGNING_PQ_KEY` is set and is not Base64 of exactly 32 bytes, the API must not start. The name of the ML-DSA-65 key is `DOCUMENT_SIGNING_KEY_NAME`.

Each dataset that the platform signs (spec 003306) must hold `pq_signature` (rule 000029 version 5 of STUPA-MAKERS/templates). The platform must sign the bytes of `data` in the canonical form of RFC 8785 with the context string `stupa-dataset-v1`. The value of `algorithm` is `ML-DSA-65`. The value of `key` is `DOCUMENT_SIGNING_KEY_NAME`.

Reason: An Ed25519 signature can be forged after a quantum computer can break Ed25519. The ML-DSA-65 signature stays valid. The derived seed turns the post-quantum signature on with the existing configuration, so the operator needs no new secret. A quantum computer that breaks Ed25519 gets the scalar of the key, not its seed, so the derived seed stays secret. The variable lets the operator change the ML-DSA key alone.

Test: A unit test derives the seed from a known seed and compares it with a fixed value. A unit test signs a dataset and examines `signature` with the Ed25519 key and `pq_signature` with the ML-DSA-65 key and the context string. A unit test starts the settings with a `DOCUMENT_SIGNING_PQ_KEY` of 31 bytes and gets an error. With a valid `DOCUMENT_SIGNING_PQ_KEY`, the public key is the key of that seed and not the derived key.
