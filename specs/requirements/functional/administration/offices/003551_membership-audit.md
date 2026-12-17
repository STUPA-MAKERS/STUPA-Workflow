---
id: "003551"
title: Each change of a membership by hand is in the audit log and can be reverted
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - backend/app/modules/teams
  - backend/app/modules/audit
---

# Each change of a membership by hand is in the audit log and can be reverted

Each add, change and removal of a membership by a person must go into the audit log with the role, the person and the term. A person with `org.audit.revert` must be able to revert it from the audit log. A revert that breaks the holder limit (spec 003505) or the overlap rule (spec 003550) must get 409.

Reason: The audit log shows who gave a role and when. A wrong entry can go back without a second wrong entry.

Test: An integration test adds, changes and removes a membership and finds three audit entries. A revert of the removal makes the membership again. A revert that breaks the holder limit gets 409.
