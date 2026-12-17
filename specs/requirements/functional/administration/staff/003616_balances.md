---
id: "003616"
title: "Remaining vacation carries over, and a correction needs a reason"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Remaining vacation carries over, and a correction needs a reason

The remaining vacation of a calendar year must be the carry-over from the year before plus the entitlement of the year, less the booked days of the effect `vacation`, plus each correction. A vacation day must lower the carry-over first. The page must show the carry-over and the entitlement apart. The platform must not let vacation expire. A holder of `org.staff.manage` must be able to book a correction of the remaining vacation or of the time credit of a different person, with a date, an amount and a reason of 1 to 500 characters. The employee must read each own correction with its reason.

Reason: Under German and European case law, vacation expires only after a notice by the employer. So a holder of the staff data books an expiry as a correction, and the platform does not decide it.

Test: A backend unit test ends a year with 4 days left, books 2 days in January and finds 2 days of carry-over and the full entitlement. A correction without a reason gets 422.
