---
id: "003320"
title: The tab Dokumente searches its documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/document_pages
  - backend/app/modules/document_store
  - frontend/src/app/pages/documents
---

# The tab Dokumente searches its documents

The list of the tab Dokumente (spec 003313) must have a search field. The search must find a document by its number, its title, its ID and its correspondent, under each value of the filter. It must find only documents that the person can read (spec 003304). The server must search, so the search covers each page of the list.

Reason: The list grows with each protocol and each Antrag. A person looks for one document by what the person knows of it. The title of a document of an element names the element (spec 003324), so the search by title finds it.

Test: A backend integration test finds a document by a part of its title and by its ID. It does not find a document that the person cannot read. A frontend unit test sends the typed text with the list request.
