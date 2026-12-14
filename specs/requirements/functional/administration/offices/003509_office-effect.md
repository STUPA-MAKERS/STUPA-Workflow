---
id: "003509"
title: An assignment acts without a new login
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/deps.py
---

# An assignment acts without a new login

An add, a change and a removal of an assignment must act on the next request of the person, without a new login, and also for an OAuth token of the MCP. A deactivated account must not hold a role from an assignment: it is no holder for a guard, a recipient or the holders on a date. Its assignments must stay as history.

Reason: A change of the holder must act at once, and a mail must not go to a deactivated account.

Test: An integration test adds an assignment and finds the permission on the next request of the same session. After the deactivation of the account, the account is not an address of the recipient `role`.
