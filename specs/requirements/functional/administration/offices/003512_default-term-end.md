---
id: "003512"
title: A manual role can have a default end of the term
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/roles
---

# A manual role can have a default end of the term

A role with the source `manual` can have a default end of the term, a day and a month. A role without it has no default end. A person who can change the role (spec 003546) sets it on the page of the role. A day that the month does not have must get 422; 29 February is allowed and means 28 February in a year without it. When a person adds a membership, the page must set the end date in advance to the first date with this day and month after the start date. The person can change or clear it. The platform must not end a membership because of the default end.

Reason: Many roles end on a fixed day of the year. The default is configuration of the role, so no date is in the code.

Test: A unit test calculates the end date in advance for a start date before, on and after the day of the default end. An integration test gets 422 for 31 April.
