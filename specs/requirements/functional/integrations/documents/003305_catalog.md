---
id: "003305"
title: The platform reads the document types from the catalog of the service
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The platform reads the document types from the catalog of the service

The platform must read the document types, their editions, titles, `schema.json` and recommended content (`recommended`, rule 000062 of STUPA-MAKERS/templates), and the schema of the fallback document, from the catalog `GET /documents` of the document service. The fallback document is a dataset without a type and an edition. The platform must not keep its own copy of a schema in the code. It may keep the last answer for at most one hour. If the service does not answer, the platform must show the last answer, or the error `documents_service_unavailable` when it has none.

Reason: A new template or edition must appear in the platform without a new release of the platform.

Test: A unit test answers the catalog with a stub, reads two types, and gets the cached answer when the stub fails.
