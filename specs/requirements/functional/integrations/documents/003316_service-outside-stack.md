---
id: "003316"
title: The document service runs outside the stack of the platform
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - deploy/
---

# The document service runs outside the stack of the platform

The compose stack of the platform (`deploy/`) must not hold the document service. The stack must pass `DOCUMENT_SERVICE_URL`, `DOCUMENT_SIGNING_KEY` and `DOCUMENT_SIGNING_KEY_NAME` (spec 003299) from `.env` to the API and to the worker. `deploy/.env.example` must say three things: the document service has no authentication, it receives personal data, and only the platform must be able to reach it.

Reason: The document service is a product of its own with its own releases. The platform cannot protect a service outside its stack, so the operator must know the risk.

Test: `docker compose config` lists no document service and passes the three values to `api` and `worker`. A test finds the three statements in `deploy/.env.example`.
