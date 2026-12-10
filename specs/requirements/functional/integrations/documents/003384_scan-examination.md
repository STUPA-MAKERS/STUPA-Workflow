---
id: "003384"
title: The platform examines the handwriting of a scan with the dataset of its printed copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/document_store/examination.py
  - backend/app/modules/document_store/client.py
  - backend/worker/documents.py
  - backend/migrations/versions/5c8d1e7a3f26_document_scan.py
  - backend/tests/integration/modules/document_pages/test_documents.py
  - backend/tests/unit/modules/document_store/test_examination.py
scope:
  - backend/app/
  - backend/worker/
---

# The platform examines the handwriting of a scan with the dataset of its printed copy

After the platform stored a version of an upload with the source `markers` (spec 003307), a worker job must send the PDF of the version and the dataset of its printed copy to `POST /documents/scan` of the service (rule 000073 of STUPA-MAKERS/templates). The upload must not wait for this job. The dataset must be this one:

| Printed copy | Dataset |
| --- | --- |
| `d` and `v` are present | The dataset in the PDF of the version `v` of the document. The platform gets it from the key `dataset` of `POST /documents/read` for that PDF. |
| `d` is present, `v` is absent | The dataset in the PDF of the newest generated version of the document that has the revision `r`. |
| `d` is absent | The dataset of an empty print (spec 003365) of the revision `r`. |

Each such version must have a scan state: `pending`, `done`, `failed` or `unreadable`. A new version of a scan has the state `pending`. After a good answer the state is `done`. The state is `unreadable` if the platform has no dataset for the printed copy, if the PDF and the dataset together are larger than 64 MiB, if the service answers 400, 413 or 422, or if no page of the answer has a page number. The job must try a version again after each other error, at most 5 times. Then the state is `failed`. A version that is not a scan must have no scan state. The job must not change the document, the PDF of the version or a dataset.

Reason: The service keeps no data, so the platform sends the dataset from which it made the printed copy. The PDF of each generated version holds its dataset (rule 000027 of STUPA-MAKERS/templates), so the platform does not store a second copy (spec 003334). The service builds the document and reads the scan, and each step can need 10 seconds. A scan that the service cannot examine is still the record of the printed copy. A printed copy from before the page number in the symbol has no page that the service can find.

Test: An integration test uploads the scan of version 1 of a document. It reads the scan state `pending`. It runs the job with a stub service. The stub gets the PDF of the version and the dataset of version 1. The test reads the state `done`. A second test uploads the scan of an empty form of an older revision and finds the ID and the edition of that revision and no `d` in the sent dataset. A third stub answers 500 five times, and the test reads `failed`. A fourth stub answers only pages with `page: null`, and the test reads `unreadable`.
