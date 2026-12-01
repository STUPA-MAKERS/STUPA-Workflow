---
id: "000089"
title: The exceptions are named
kind: style
status: removed
owner: frederikbeimgraben
updated: 2026-12-01
scope:
  - backend/app/
  - backend/worker/
  - frontend/src/app/
  - frontend/vendor/ui-kit
  - mcp/
  - typst/typst_service/
---

# The exceptions are named

The rules (spec github.com/frederikbeimgraben/spezi-functional:000001) to (spec 000088) must not apply to these parts:

- SQLAlchemy ORM rows and Alembic migrations
- tests
- `try`, `with` and `raise`
- Pydantic validators and framework wiring
- Angular signals in event handlers
- ngx-formly field configs and Reactive Forms
- DOM APIs and RxJS subscriptions

Reason: The library or the language needs them in this form.
