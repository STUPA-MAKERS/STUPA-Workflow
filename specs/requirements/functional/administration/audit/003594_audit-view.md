---
id: "003594"
title: org.audit.view reads the audit log and starts a chain check
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "000293"
implementation: null
scope:
  - backend/app/modules/audit
  - backend/app/modules/audit_log
---

# org.audit.view reads the audit log and starts a chain check

`org.audit.view` must be the permission to read the audit log and to start a check of its hash chain (spec 000292). `org.audit.revert` must be the permission to undo a change. Each route of the audit log must need exactly one of the two permissions. The catalogue must hold no separate key for the chain check.

Reason: A chain check reads the log and compares its hashes. It shows nothing that the read does not show, and a limit of one check in 5 minutes guards the load. A second key gave no protection.

Test: An integration test reads the log and starts a check as a person with only `org.audit.view` and gets 200 each time. The same person gets 403 for a revert. A person with only `org.audit.revert` gets 403 for the read and for the check.
