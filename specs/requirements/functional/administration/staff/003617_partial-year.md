---
id: "003617"
title: "The entitlement of a partial year is a proposal"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The entitlement of a partial year is a proposal

When an employment starts or ends within a calendar year, the platform must propose one twelfth of the yearly entitlement per full month of the employment in that year. A part of half a day or more must round up to a full day. A holder of `staff.manage` must confirm or change the proposal. Until the confirmation, the page of the employment must show the proposal with a mark.

Reason: § 5 BUrlG has cases without twelfths, for example an end in the second half of the year. The administration knows the case.

Test: A backend unit test starts an employment on 1 April with 30 days and finds a proposal of 23 days.
