---
id: "003720"
title: New asymmetric cryptography is post-quantum where a standard exists
kind: non-functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/
  - mcp/
---

# New asymmetric cryptography is post-quantum where a standard exists

Each new use of asymmetric cryptography in the platform must use a post-quantum algorithm when a standard for that use exists and the platform controls both ends. A signature must use ML-DSA (FIPS 204) beside the classic algorithm. A key exchange or an encryption to a public key must use ML-KEM (FIPS 203) in a hybrid with X25519. An existing classic signature or ciphertext must stay readable. A change to a post-quantum algorithm must not break a reader of the previous version.

These uses stay classic, because the other end or the standard decides the algorithm:

| Use | Algorithm | Cause |
| --- | --- | --- |
| Web Push (VAPID and the payload) | ES256, P-256 | RFC 8291 and RFC 8292 define no other algorithm, and the browser examines them. |
| The `id_token` of the login | RS256 | The identity provider signs it. |
| The TLS certificates | RSA or ECDSA | No public certificate authority issues a post-quantum certificate. |

Outgoing TLS of the API, the worker and the MCP server must use the default groups of OpenSSL 3.5 or later. These defaults offer X25519MLKEM768 first.

Reason: A quantum computer can break RSA, ECDSA, Ed25519 and X25519 in the future. A recorded ciphertext can then be decrypted, and a forger can sign with an old key. The hybrid stays safe while one of its two algorithms holds. A reader of the previous version keeps working, so a change needs no step of the operator at the same time.

Test: A unit test finds the version of OpenSSL of the Python runtime at 3.5 or later. The tests of spec 003721 and 003722 examine the two post-quantum uses.
