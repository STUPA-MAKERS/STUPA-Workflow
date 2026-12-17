---
id: "003540"
title: Each active account holds the role member of the root team without a membership
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Each active account holds the role member of the root team without a membership

Each account that is active and not merged must hold the role `member` of the root team. The platform must write no membership for this role. A request that writes a membership of this role or an OIDC mapping to it must get 422. No member list, no history and no count of members must show the holders of this role. The role must give its holder `team.view` in the root team, also when the role does not hold this permission. This `team.view` must act only in the root team and in no other team.

Reason: Each account has the rights of a member, so a row for each account holds no information. A list of all accounts in the member list of the root team would show each person to each person. The root team stands for the organisation, so each account reads its page and its Info.

Test: An integration test makes an account and finds the permissions of the role `member` without a membership row. The account reads the root team and gets 404 for a different team. A deactivated account has the permissions no more. The member list of the root team does not hold the account. A membership of the role gets 422.
