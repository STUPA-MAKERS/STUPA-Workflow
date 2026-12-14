---
id: "003511"
title: An assignment follows the merge and the erasure of an account
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/modules/admin/principal_merge.py
  - backend/app/modules/privacy
---

# An assignment follows the merge and the erasure of an account

The merge of two accounts (spec 000157) must move the assignments of the merged account to the account that stays. A merge that breaks the holder limit (spec 003505) or the overlap rule (spec 003506) must get 409 with the role. The erasure of an account must keep its assignments as history with the anonymized account, like the other references to an erased account.

Reason: The history must stay complete, and a merge must not give a role more holders than its limit.

Test: An integration test merges two accounts and finds the assignment at the account that stays. A merge that breaks the limit gets 409. After an erasure the history keeps the assignment without the name.
