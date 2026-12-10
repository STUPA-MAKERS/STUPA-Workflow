---
id: "003366"
title: An upload of an empty form becomes a new document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# An upload of an empty form becomes a new document

If `metadata` of the answer of the read (spec 003307) has no `d`, the type `t` must be a document form (spec 003368), and `r` must be a revision of it (spec 003369). The upload must then become a new document without `from`. The document must have the ID, the edition and the title of the revision `r` (spec 003324). The upload must be the first version of the document, with the origin `uploaded` and the revision `r` (spec 003373). The platform must accept the upload also when `r` is not the newest revision of the form, when the form is not active and when the form is deleted (spec 003372). Each upload of such a PDF must make one new document. In each other case the platform must refuse the upload (spec 003330).

Reason: Each filled copy of an empty paper is a document of its own, so its scan cannot be a version of an older document. A paper can be older than the newest revision of its form. The symbol names the revision of the print, so the document shows the ID and the edition that are on the paper. A person filled the paper while the form was in use, so a later change or delete of the form must not stop its record.

Test: An integration test uploads two PDFs. Their stub answer names a form and its first revision, with the edition `2026-01`, and no `d`. The form has a second revision with the edition `2026-02`. The test reads two new documents with the edition `2026-01`, one uploaded version each and no `from`. It deletes the form, uploads a third PDF and reads a third document. A fourth upload names the type of an Antragsart and no `d` and gets `document_not_recognized`.
