---
id: "003388"
title: The detail of a scan shows each field with handwriting
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/document_pages/router.py
  - backend/app/modules/document_store/service.py
  - frontend/src/app/pages/documents/document-detail.component.html
  - mcp/antragsplattform_mcp/tools/documents.py
  - backend/tests/integration/modules/document_pages/test_documents.py
  - frontend/src/app/pages/documents/document-detail.component.spec.ts
scope:
  - backend/app/
  - frontend/src/app/pages/documents
  - mcp/
---

# The detail of a scan shows each field with handwriting

The platform must store the answer of the scan (spec 003384) with the version: for each field its `path`, `kind`, `page`, `state`, `filled`, `value` and `ink`. It must store the image of each filled field as an object in the object storage, beside the PDF of the version. If the version is the current version, the detail of the document (spec 003345) must show each field that has `filled` = `true`: its label (spec 003332), the options with a cross for a field of the kind `choice`, the text if the service gives one, and a button that opens the image of the field. This also applies to a field of the kind `signature`. The detail must not show the image in the row. The button must open the image in the file viewer of the kit as a layer over the page. The detail must not show a field that is not filled, and it must not show `ink`. A person who can read the document (spec 003304) must be able to load the image of a field. Each other person must get 404. The detail must not show a text about the scan state. The platform must delete the images with the version of their document (spec 003359, 003364). The platform must not change a document, an element or a dataset with these values. An audit entry must not hold a value or an image of a field (spec 003314).

Reason: A person who files a scan sees what a person wrote on the printed copy without a search in the PDF. The service reads no text yet, so the image is the content of a text field. The image of a signature field shows that a person signed. The platform does not check the signature. The image is a part of the stored PDF, so it has the same read rule and the same life.

Test: An integration test runs the scan job with a stub answer: a filled text field with an image, an empty text field, a choice field with one option, and a filled signature field with an image. The versions of the document show three fields, each with a button for its image: the text field, the choice field with its option, and the signature field. An observer without the read of the document gets 404 for the image. The test deletes the document and finds no object of an image. A frontend unit test finds no image in a field row, opens the file viewer with the button, and finds no text about the scan state for the states `pending`, `done` and `failed`.
