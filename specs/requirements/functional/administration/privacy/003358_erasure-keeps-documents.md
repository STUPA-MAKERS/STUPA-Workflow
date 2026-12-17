---
id: "003358"
title: An erasure keeps the documents and names them
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/privacy
  - backend/app/modules/document_store
---

# An erasure keeps the documents and names them

The erasure or the anonymization of an Antrag must not delete a document with `from` = that Antrag. It must not change a version of such a document. The answer of the erasure must name each of these documents with its number, its title and the count of its versions. The answer of the erasure of a person must also name each document without an element that this person made. Such a document has an empty `from` and comes from a document form or from an upload. The admin sees these documents on the privacy page (spec 003901).

Reason: A stored PDF holds the personal data of its Antrag, and it can be a signed record with a retention duty. Thus a person must decide on each document. The list tells the admin where the data still is.

Test: An integration test anonymizes an Antrag that has a document with two versions. It finds the document with its two versions and their PDFs. It finds the number of the document in the answer of the erasure. A second test runs the erasure of a person who made a document from a document form and an upload, and finds both in the answer.
