---
id: "003476"
title: The platform checks a file without storing it
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/
---

# The platform checks a file without storing it

Each signed-in person must be able to send the files of an upload (spec 003307, 003382) to `POST /api/documents/check`. The platform must scan the bytes of each file (spec 000181) and refuse a file with a finding. It must then read the PDF with `POST /documents/read` (rule 000041 of STUPA-MAKERS/templates). It must store nothing and write no audit entry. The answer must give these facts:

- the state of the signature;
- the signer: `name`, `algorithm` and the Base64 `key` of the `signer` of the read answer, and whether the key is the public key of the current `DOCUMENT_SIGNING_KEY` (spec 003301), or NULL;
- the same file: the document and the number of the version whose file has the same SHA-256 (spec 003468), or NULL;
- the document: the document whose UUID is `d` of `metadata` (spec 003328), or NULL;
- the type and the revision that `t` and `r` name, or NULL;
- whether an upload of the file is possible, and else the code of the refusal that the upload would give (spec 003330, 003389).

The same file and the document must give the ID, the number and the title of the document only when the person may read it (spec 003304). Else they must give only that a document exists. With the state `unknown_key` the signer must give `name` and the key NULL.

Reason: A person sees what the platform knows about a file before an upload changes anything. A check is only a read, so each person who sees the page "Dokumente" may use it. A hit does not tell more than the read rights allow.

Test: An integration test checks a PDF of a document of the platform. It reads the state `valid`, the algorithm `Ed25519+ML-DSA-65`, the key of the platform with `own` true, the document and possible true, and no new version and no audit entry. A person without a read right on the document gets that a document exists, without its ID. A PDF with the state `invalid` gets possible false with `document_signature_invalid`. A file with a scan finding is refused.
