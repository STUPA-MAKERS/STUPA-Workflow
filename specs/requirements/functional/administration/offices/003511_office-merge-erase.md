---
id: "003511"
title: A merge of accounts joins the memberships
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/admin/principal_merge.py
  - backend/app/modules/privacy
---

# A merge of accounts joins the memberships

The merge of two accounts (spec 000157) must move the memberships of the merged account to the account that stays. When both accounts have memberships of one role whose terms overlap or touch, the merge must join them into one membership. The joined membership must have the earliest start and the latest end, and no end when one of them has no end. The lists of represented persons (spec 003563) of joined memberships must become one list. The merge must get 409 `holder_limit_exceeded` with the role only when the result breaks the holder limit (spec 003505). The merge must then run the sync of the account that stays (spec 003556).

Reason: Both accounts of one person often hold the same roles from the same OIDC groups. A refusal on each overlap would stop almost each merge. A join keeps the history and adds no holder.

Test: An integration test merges two accounts with memberships of one role that overlap and finds one membership with the earliest start and the latest end at the account that stays. Two terms with a gap of one day stay two memberships.
