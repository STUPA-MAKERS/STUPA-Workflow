---
id: "003315"
title: Each PDF of the platform comes from the document service and is a document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Each PDF of the platform comes from the document service and is a document

Each PDF that the platform makes must come from the document service (spec 003306): the protocol, the PDF of an Antrag and the export of a Haushaltsplan. The platform must not make a PDF in any other way. Each such PDF must be stored as a document (spec 003302) with `from` = the protocol, the Antrag or the plan version (spec 003303, 003317). A protocol must have two documents: the internal PDF with the variant `internal` and the redacted public PDF with the variant `public`. A new render of the same element must add a version to its document of the same variant (spec 003309) and must not make a second document. The export of a Haushaltsplan must use its own document type of the catalog. Until the catalog has this type, only this export may still use the typst service; after that, the platform must have no typst service.

Reason: A printed protocol or Antrag can come back as a signed scan to the same document, as a document from the tab can. One render path means one look and one place for each PDF.

Test: An integration test with a stub service renders a protocol two times and reads two documents, `internal` and `public`, each with two versions and `from` = the protocol.
