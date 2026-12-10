---
id: "003327"
title: A failed render stores nothing
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A failed render stores nothing

If the service answers 422 to a render (spec 003306), the platform must answer 422 `document_data_invalid` with the `errors` of the service. If the service answers with a different error, or gives no answer in `DOCUMENT_SERVICE_TIMEOUT_SECONDS`, the platform must answer 503 `documents_service_unavailable`. In each of these cases the platform must store no version. A document without a version must not stay.

Reason: A person must see why there is no PDF. A row without a PDF would show in the list as a document that nobody can open.

Test: An integration test with a stub service gets `document_data_invalid` with the errors for a 422. It gets `documents_service_unavailable` for a 500 and for a stub that does not answer. After each of them it finds no new document and no new version.
