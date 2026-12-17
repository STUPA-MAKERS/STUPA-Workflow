---
id: "000470"
title: The audit read is global
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/admin/service/rbac.py
scope:
  - backend/app/modules/audit
---

# The audit read is global

`org.audit.view` must be granted only to a global role.

Reason: The permission has no team scope and shows every entry.
