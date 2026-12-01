---
id: "000035"
title: basedpyright checks in the strict mode
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - specs/
---

# basedpyright checks in the strict mode

`typeCheckingMode` of basedpyright in `pyproject.toml` must be `strict`.

Reason: The strict mode also finds a value with an unknown type, so the checker knows each type (spec 000002).

Test: `typeCheckingMode = "strict"` in `pyproject.toml`.
