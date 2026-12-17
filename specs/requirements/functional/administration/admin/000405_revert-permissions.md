---
id: "000405"
title: A revert needs the right of the original change
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/config_revision/revert.py
  - backend/app/modules/audit_log/router.py
scope:
  - backend/app/modules/config_revision
  - backend/app/modules/audit
---

# A revert needs the right of the original change

A revert must need `org.audit.revert` and the permission of the original change: `org.admin.form.manage`, `org.admin.flow.manage` or `org.admin.site.manage` for config, `org.application.status.change` for a status change, `org.finance.budget.configure` or `org.finance.booking.manage` for budget.
