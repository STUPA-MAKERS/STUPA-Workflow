---
id: "003358"
title: An erasure keeps the documents and names them
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/privacy
  - backend/app/modules/document_store
---

# An erasure keeps the documents and names them

The erasure or the anonymization of an Antrag must not delete a document with `from` = that Antrag. It must not change a version of such a document. The list that the admin sees for the erasure (spec 002532) must name each of these documents with its number, its title and the count of its versions. The list of the erasure of a person must also name each document from a document form that this person made.

Reason: A stored PDF holds the personal data of its Antrag, and it can be a signed record with a retention duty. Thus a person must decide on each document, as for a copy in Paperless. The list tells the admin where the data still is.

Test: An integration test anonymizes an Antrag that has a document with two versions. It finds the document with its two versions and their PDFs. It finds the number of the document in the list of the erasure.
