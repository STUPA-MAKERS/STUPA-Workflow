---
id: "003341"
title: A document form has signature fields
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# A document form has signature fields

In the editor of a document form, an admin must be able to add, change, move and remove signature fields (rule 000053 of STUPA-MAKERS/templates). Each signature field must have a role text, an optional statement and an optional role of any team (spec 003517). When a field names a role, the dialog of a new document must fill the name of the field in advance with the name of the person who holds the role on `data.date` (spec 003706, 003557), when exactly one person holds it. The person who makes the document can change or clear the name. A form without a signature field must make a document without signature fields. A role that a field names cannot be deleted (spec 003544).

Reason: Only the installation knows who signs a paper and what the person confirms. The name of the signer differs per document, so the person who makes the document types it (spec 003344). For a role with a history, the platform knows the holder on the date and saves the typing.

Test: A backend unit test stores a form with two signature fields and builds a dataset. It reads two entries in `data.signatures` with their roles. A form without them gives no key `signatures`. An integration test names a role with one holder at a field and finds the name of the holder in advance in the dialog data; with two holders the name is empty.
