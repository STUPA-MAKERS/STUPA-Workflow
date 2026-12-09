---
id: "003330"
title: The platform refuses an upload that it cannot match
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The platform refuses an upload that it cannot match

The platform must answer 422 `document_not_recognized` to an upload (spec 003307) in each of these cases:

| Case | Condition |
| --- | --- |
| No file | The file is not a PDF, a PNG image or a JPEG image, or the service cannot read it. |
| No source | The answer has the source `none`. |
| No name | `metadata` has no `t` or no `r`, or one of its values is not a UUID in the form of (spec 003328). |
| No type | No document type has the UUID in `t` (spec 003368). |
| No revision | The type `t` has no revision with the UUID in `r` (spec 003369). |
| No document | `d` is present, and no document has this UUID. |
| Wrong document | `d` is present, and no version of the document has the revision `r` (spec 003373). |
| No form | `d` is absent, and the type `t` is not a document form (spec 003366). |

In each of these cases the platform must store nothing. The tab must show the error at the upload.

Reason: Each printed copy of the platform names a type and a revision of the platform, so a true scan always names them. The platform did not write a symbol whose values do not agree, and it must not guess the document. A printed copy of an element without `d` is a view and no document (spec 003337). A different PDF is an attachment and has its own place at an element.

Test: An integration test uploads five PDFs. The stub answer of the first has the source `none`. The `t` of the second names no type. The `r` of the third is a revision of a different type. The `d` of the fourth names no document. The fifth names the type of an Antragsart and has no `d`. The test gets `document_not_recognized` each time and finds no new document and no stored object.
