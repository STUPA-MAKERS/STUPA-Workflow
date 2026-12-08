---
id: "003316"
title: The document service runs outside the stack of the platform
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - deploy/
---

# The document service runs outside the stack of the platform

The compose stack of the platform (`deploy/`) must not hold the document service. The stack must pass `DOCUMENT_SERVICE_URL`, `DOCUMENT_SIGNING_KEY` and `DOCUMENT_SIGNING_KEY_NAME` (spec 003299) from `.env` to the API and the worker. The operator must run the document service as its own service and must make sure that only the platform can reach it, because the service has no authentication (spec github.com/STUPA-MAKERS/templates:000033).

Reason: The document service is its own product with its own releases, and other programs can use it too.

Test: `docker compose config` lists no document service and passes the three values to `api` and `worker`.
