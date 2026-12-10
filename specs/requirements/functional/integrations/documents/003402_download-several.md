---
id: "003402"
title: Several documents download as one ZIP file
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation:
  - backend/app/modules/document_pages
  - frontend/src/app/pages/documents
scope:
  - backend/app/modules/document_pages
  - frontend/src/app/pages/documents
---

# Several documents download as one ZIP file

`POST /api/documents/download` must take the IDs of 1 to 50 documents and answer one ZIP file with the name `Dokumente.zip`. The ZIP file must hold the PDF of the current version of each document, with the name `<number>_v<version>.pdf` (spec 003309). The route must check the read of each document (spec 003304). When one ID is unknown or the person cannot read it, the route must answer 404 and no ZIP file.

Reason: The multiple selection of the Dokumente downloads several documents at once (spec 003284). One file is easier to keep than many downloads, and browsers often block many downloads at once.

Test: An integration test downloads two documents and finds two PDFs with their names in the ZIP file. A request with a document that the person cannot read answers 404.
