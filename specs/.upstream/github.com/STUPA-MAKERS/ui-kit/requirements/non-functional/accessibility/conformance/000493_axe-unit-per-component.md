---
id: "000493"
title: Every shared component has a jest-axe test
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation: null
scope:
  - src/lib
---

# Every shared component has a jest-axe test

Every component of the kit must have a jest-axe test.
The test must render each state of the component and expect no violations.

Reason: A shared component appears on many pages, so one error repeats on each of them.

Test: A contract spec that finds a shared component without `toHaveNoViolations`.
