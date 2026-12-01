---
id: "000148"
title: The old format is replaced when the product drops it
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - specs/
scope:
  - specs/
---

# The old format is replaced when the product drops it

The old protocol spec of a change that breaks a format (spec 000030) must get `status: replaced` when the product no longer uses the old format.

Reason: The status shows which format is in force.

Test: Review.
