---
id: "003383"
title: An upload shows one printed copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/document_store/scans.py
  - backend/app/modules/document_store/service.py
  - backend/migrations/versions/b6e2f49a0d13_document_version_pages.py
scope:
  - backend/app/
---

# An upload shows one printed copy

If the answer of the read (spec 003307) has the source `markers`, the platform must use the list `pages` of the answer (rule 000041 of STUPA-MAKERS/templates). The service reads at most 20 pages of one request. Thus the platform must send a PDF with more pages in parts of 20 pages. It must refuse a PDF with more than 100 pages with 422 `document_scan_too_long`.

The name of a page is `t`, `r`, `d` and `v` from the key `data` of its symbol. Each page with a symbol must have the same name, and no two pages must have the same page number (`page` of the symbol). If not, the upload shows more than one printed copy. The platform must then refuse it with 422 `document_scan_mixed` and store nothing. The answer must name the pages of the upload that have a different name or a page number that comes again. A page without a symbol belongs to the printed copy.

If the pages with a symbol are not in the sequence of their numbers, the platform must put them into this sequence. A page without a symbol must stay behind the page that it followed. In each other case the platform must store the bytes of the upload as they are. The platform must not change the content of a page. The version must store, for each of its pages, the number of the page in the document and if the service aligned the page.

Reason: Each page of a printed copy of the platform names its document and its page (rule 000009 of STUPA-MAKERS/templates). Two copies of one empty form have the same name, so only a page number that comes again shows the second copy. The service compares only the ID, the edition and the address of a symbol with a dataset (rule 000073 of STUPA-MAKERS/templates), so it cannot tell two copies apart. A refused upload stores nothing, so a second try does not make a document twice. A page without a symbol is the back of a page, an Anlage or a receipt.

Test: A unit test gives the pages (A2, A1) and reads the sequence (A1, A2). It gives (D1, X, D2), where X has no symbol, and reads (D1, X, D2). An integration test uploads the pages (A1, A2, A1, A2) of two copies of one empty form and gets `document_scan_mixed` with the pages 3 and 4 and no new document. A second test uploads the pages of two documents and gets `document_scan_mixed`. A third test uploads a PDF of 25 pages and finds two read calls. A PDF of 101 pages gets `document_scan_too_long`.
