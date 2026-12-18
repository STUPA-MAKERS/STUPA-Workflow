---
id: "003635"
title: "A merge of accounts moves the employment"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
---

# A merge of accounts moves the employment

When an admin merges two accounts and only the account that goes away has an employment, the employment and all its data must move to the account that stays. When both accounts have an employment, the merge must answer 409 `staff_employment_conflict` and must change nothing. Each decision, close, sign-off and correction of the account that goes away must name the account that stays after the merge.

Reason: A person with two accounts has one employment. Two employments cannot join without a decision of a person, so the admin first ends or deletes one of them.

Test: An integration test merges an account with an employment into an account without one and finds the months at the account that stays. With two employments it gets 409.
