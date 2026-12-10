---
id: "003334"
title: Only a version of a document form stores its data
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/
---

# Only a version of a document form stores its data

A generated version of a document from a document form (spec 003343) must store `data` of its dataset in the database, and the kind and the id of each chosen element (spec 003427). A version of a document of an element must not store its dataset outside its PDF.

Reason: The values of a document form exist only in the dialog of the person, so the platform must keep them. The data of an element is in the element, and the PDF holds the dataset as an attached file (rule 000027 of STUPA-MAKERS/templates). The dataset of a protocol holds each image and each Anlage in Base64, so a second copy would be large and would be a second place for personal data.

Test: An integration test makes a document from a document form and reads its `data` from the version. It finalizes a protocol and finds no dataset in the rows of its versions.
