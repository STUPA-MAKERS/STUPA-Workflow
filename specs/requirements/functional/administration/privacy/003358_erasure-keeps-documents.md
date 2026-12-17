---
id: "003358"
title: An erasure keeps the documents and names them
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/privacy
  - backend/app/modules/document_store
---

# An erasure keeps the documents and names them

The erasure or the anonymization of an Antrag must not delete a document with `from` = that Antrag. It must not change a version of such a document. The admin who does the erasure must see a list that names each of these documents with its number, its title and the count of its versions. The list of the erasure of a person must also name each document from a document form that this person made and each document of the feature `staff` of that person (spec 003634).

Reason: A stored PDF holds the personal data of its Antrag, and it can be a signed record with a retention duty. Thus a person must decide on each document. The list tells the admin where the data still is.

Test: An integration test anonymizes an Antrag that has a document with two versions. It finds the document with its two versions and their PDFs. It finds the number of the document in the list of the erasure.
