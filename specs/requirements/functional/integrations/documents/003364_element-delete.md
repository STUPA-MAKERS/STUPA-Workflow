---
id: "003364"
title: The delete of an element deletes its documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# The delete of an element deletes its documents

When the platform deletes an Antrag, a protocol or a version of a Haushaltsplan, it must delete each document with `from` = that element, with each version, each stored PDF and each link of the document. The rows must leave in the transaction of the delete. An anonymization does not delete its Antrag, so it must delete no document (spec 003358).

Reason: A document of an element has no reader and no content without its element. `from` is no foreign key, so the database does not delete the document on its own.

Test: An integration test deletes a draft Antrag that has a document. It finds no row and no object of the document.
