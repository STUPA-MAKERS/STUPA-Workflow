---
id: "001852"
title: The message goes to each member of the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-18
tests:
  - "backend/tests/integration/modules/team_pages/test_team_notify.py:test_manager_notifies_every_active_member"
implementation:
  - backend/app/modules/team_pages/notify.py
  - backend/app/modules/notifications/mail.py
scope:
  - backend/app/modules/team_pages
  - backend/app/modules/notifications
---

# The message goes to each member of the team

A message must go to each member of the team (spec 003519), the substitutes included, also in a team with `meetings` on. A recipient needs an active account with an e-mail address. The sender must get the message too. A person must get one mail, whatever the number of the roles of the person. A former member must not get it. The mail must name the team and the sender, and its Reply-To must be the address of the sender. The answer of a send must tell the number of recipients only, never their addresses.

Reason: A substitute can take a seat in the next meeting, so a substitute must know what the team knows. The members answer the sender, not the platform. The sender sees in the own copy what the members got.

Test: A backend test of the recipient set with a voting member, a substitute and a former member (the first two get the mail, the former member gets none), of the Reply-To header and of the answer.
