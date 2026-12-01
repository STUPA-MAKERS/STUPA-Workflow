---
id: "000018"
title: The target version of ruff is Python 3.13
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - specs/
---

# The target version of ruff is Python 3.13

`target-version` of ruff in `pyproject.toml` must be `py313`.

Reason: ruff then proposes the forms of Python 3.13 (spec 000001).

Test: `target-version = "py313"` in `[tool.ruff]` of `pyproject.toml`.
