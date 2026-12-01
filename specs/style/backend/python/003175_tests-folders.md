---
id: "003175"
title: The Python tests are in backend/tests and in the tests package of the MCP server
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
replaces:
  - "github.com/frederikbeimgraben/spezi-python:000007"
implementation: null
scope:
  - backend/
  - mcp/
---

# The Python tests are in backend/tests and in the tests package of the MCP server

The tests of the backend, of the worker and of `scripts/` must be in `backend/tests/`. The tests of the MCP server must be in `mcp/antragsplattform_mcp/tests/`.

Reason: The backend keeps its code in `app/` and has no `src/` folder. The MCP server ships its tests in its package.

Test: Review.
