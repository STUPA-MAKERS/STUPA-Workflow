---
id: "003616"
title: "Remaining vacation carries over"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Remaining vacation carries over

The remaining vacation of a calendar year must be the carry-over from the year before plus the entitlement of the year, less the booked `vacation` days. A `vacation` day must lower the carry-over first. The page must show the carry-over and the entitlement apart. The platform must not let vacation expire. A holder of `staff.manage` must be able to book a correction of the remaining vacation or the time credit with a reason of 1 to 500 characters.

Reason: Under the case law of BAG and EuGH, vacation expires only after a notice by the employer. The administration books an expiry as a correction.

Test: A backend unit test ends a year with 4 days left, books 2 days in January and finds 2 days of carry-over and the full entitlement.
