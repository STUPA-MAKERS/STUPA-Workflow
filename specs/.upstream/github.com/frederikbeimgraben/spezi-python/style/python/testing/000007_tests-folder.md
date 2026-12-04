---
id: "000007"
title: Python tests are in tests/
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation: null
scope:
  - specs/
---

# Python tests are in tests/

Python tests must be in the folder `tests/` next to `src/`, in the folder that holds the `pyproject.toml` of the Python project. This folder can be a subfolder of the repository.

Reason: One place for tests makes the test of a rule easy to find.

Test: A review checks the folder.
