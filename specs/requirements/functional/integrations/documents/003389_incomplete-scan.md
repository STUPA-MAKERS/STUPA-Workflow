---
id: "003389"
title: The platform refuses a scan that does not show each page of its printed copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/document_store/scans.py
  - backend/app/modules/document_store/service.py
  - frontend/src/app/pages/documents/documents-page.component.ts
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# The platform refuses a scan that does not show each page of its printed copy

Before the platform stores an upload with the source `markers` (spec 003307, 003383), it must find the number of pages of the printed copy. This is the number of pages of the PDF from which the printed copy was made:

| Printed copy | PDF |
| --- | --- |
| `d` and `v` are present | The PDF of the version `v` of the document. |
| `d` is absent | The empty print (spec 003365) of the revision `r`. |

The upload must show a page with a symbol for each page number from 1 to this number. If a page number is absent, the platform must refuse the upload with 422 `document_scan_incomplete` and store nothing. The answer must name the absent page numbers. The tab Dokumente must show the error with these page numbers.

A printed copy whose symbol has no key `page`, or that has `d` but no `v`, was made before this rule. For it, the platform must not make this check.

Reason: A version of a scan is the record of the printed copy. A record with a missing page is not complete, so the person must scan the printed copy again. A refused upload stores nothing, so a second try does not make a version twice. The page number of the symbol (rule 000009 of STUPA-MAKERS/templates) and the PDF of the printed copy give the platform each page that it expects, also the last one.

Test: A unit test gives the pages 1 and 3 of a printed copy with 3 pages and reads the absent page 2. A second unit test gives the pages 1 and 2 of a printed copy with 3 pages and reads the absent page 3. An integration test uploads the scan of the pages 1 and 2 of version 1 of a document with 3 pages and gets `document_scan_incomplete` with the page 3 and no new version. A second test uploads the pages of an empty form of 2 pages in the sequence 2, 1 and gets a new document. A third test uploads a printed copy whose symbol has no key `page` and gets a new version.
