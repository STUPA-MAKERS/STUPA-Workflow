---
id: "003320"
title: The tab Dokumente searches its documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/modules/document_pages
  - backend/app/modules/document_store
  - frontend/src/app/pages/documents
---

# The tab Dokumente searches its documents

The list of the tab Dokumente (spec 003313) must have a search field. The search must find a document by its number, its title, its type and its correspondent, in each segment, and must find only documents that the person sees (spec 003304). The server must search, so the search covers every page of the list.

Reason: The list grows with each protocol and each Antrag, and a person looks for one document by what they know of it.

Test: A backend integration test finds a document by a part of its title and by its type, and does not find a document that the person does not see. A frontend unit test sends the typed text to the list request.
