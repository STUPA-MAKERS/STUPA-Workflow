---
id: "003617"
title: "The entitlement of a partial year is a proposal"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The entitlement of a partial year is a proposal

When an employment starts or ends within a calendar year, the platform must propose one twelfth of the yearly entitlement for each full month of the employment in that year. A part of half a day or more must round up to a full day, a smaller part must round down. A holder of `org.staff.manage` must confirm or change the proposal. Until the confirmation, the proposal must count as the entitlement, and the page must show it with a mark, as in (spec 003609).

Reason: The law has cases without twelfths, for example an end in the second half of the year (§ 5 BUrlG). The holder of the staff data knows the case.

Test: A backend unit test starts an employment on 1 April with 30 days and finds a proposal of 23 days with the mark. After the confirmation, the mark is gone.
