---
id: "003443"
title: The state signed shows the name of the algorithm
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-12-14
replaced_by:
  - "003475"
scope:
  - frontend/src/app/pages/documents
---

# The state signed shows the name of the algorithm

The platform must show the state `signed` of a signature with the words "Ed25519" in each UI language. This applies at a document and at a version (spec 003309, 003345). The other states keep their words.

Reason: The word "Signiert" can be confused with a handwritten signature on a printed copy ("Unterschrieben"). The name of the algorithm (spec 003306) tells that the platform signed the dataset with its key.

Test: A frontend unit test shows a document whose current version has the state `signed`. It finds "Ed25519" at the facts of the document and at the version row, and it does not find "Signiert".
