---
id: "003174"
title: A Python data type is a frozen dataclass or a frozen Pydantic model
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
replaces:
  - "github.com/frederikbeimgraben/spezi-python:000026"
implementation: null
scope:
  - backend/app/
  - backend/worker/
  - mcp/
  - typst/typst_service/
---

# A Python data type is a frozen dataclass or a frozen Pydantic model

A Python data type must be a `@dataclass(frozen=True, slots=True)` or a Pydantic model with `frozen=True`. A SQLAlchemy ORM model must stay mutable.

Reason: The API validates its data with Pydantic, and SQLAlchemy writes a row through its attributes. Both cannot be a frozen dataclass.

Test: Review.
