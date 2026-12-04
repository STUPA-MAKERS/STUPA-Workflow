---
id: "003176"
title: basedpyright checks in the standard mode
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
replaces:
  - "github.com/frederikbeimgraben/spezi-python:000035"
implementation:
  - backend/pyproject.toml
  - mcp/pyproject.toml
scope:
  - backend/pyproject.toml
  - mcp/pyproject.toml
---

# basedpyright checks in the standard mode

`typeCheckingMode` of basedpyright in `backend/pyproject.toml` and in `mcp/pyproject.toml` must be `standard`.

Reason: The backend and the MCP server do not pass the strict mode. SQLAlchemy and Pydantic give many types that the strict mode refuses.

Test: Review of the two files.
