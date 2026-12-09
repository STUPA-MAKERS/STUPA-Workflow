---
id: "003386"
title: A scan with a missing page is stored and shows the missing pages
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# A scan with a missing page is stored and shows the missing pages

The platform must accept an upload (spec 003307) that does not show each page of its printed copy. The detail of the version (spec 003345) must list the missing pages. A page is missing in each of these cases:

| Case | Condition |
| --- | --- |
| Gap | The upload shows no page with this number, and it shows a page with a larger number. |
| Field | A field of the scan (spec 003385) on this page has the state `missing`. |

The detail must also list each page of the upload that has a symbol and that the service could not align. The upload must show a warning with the missing pages.

Reason: A printed copy with a missing page is still a record, and a person can scan it again as a new version. The person must see at once that the scan is not complete. The platform knows the last page of a document only from its fields, so a missing last page without a field does not show.

Test: A unit test gives an upload with the pages 1 and 3 and reads the missing page 2. An integration test runs the scan job with a stub answer whose field on page 2 has the state `missing`. The versions of the document show the missing page 2.
