---
id: "003342"
title: A change of a document form does not change a document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A change of a document form does not change a document

A document must keep the ID, the edition, the title and the data that it got when a person made it. Each version must keep its revision (spec 003373). A change or the delete of its document form must not change the document or one of its versions. A change of the form must apply only to a document and to an empty form that a person makes after the change. A document must not need its form to show or to download.

Reason: A document is a record of a paper that exists. A new revision of the form applies to the next paper and not to an old one. The old revision stays (spec 003372), so the platform still knows what the old paper is.

Test: An integration test makes a document from a form. It changes the edition and a label of the form and then deletes the form. It reads the document with its first edition and its first revision and downloads its PDF.
