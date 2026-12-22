---
id: "003614"
title: "A request beyond the balance is allowed and gets a mark"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A request beyond the balance is allowed and gets a mark

A request must be possible when the remaining vacation or the time credit is lower than the request. The preview (spec 003612) and the request in the list of the approver must then have a mark, as in (spec 003609), with an optional text from the settings. The preview must count the other open requests of the employee as booked. The balance may become negative.

Reason: The approver decides about an advance in a single case. A block would need a manual way around it.

Test: A backend unit test requests 5 days with 3 days left and finds the mark for a request beyond the balance in the read of the request.
