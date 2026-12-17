---
id: "000458"
title: The data export is an audited XLSX
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/privacy/router.py
  - backend/app/modules/privacy/service.py
  - backend/app/shared/xlsx.py
scope:
  - backend/app/modules/privacy
---

# The data export is an audited XLSX

`GET /admin/privacy/export` must need `org.privacy.export` (spec 003584). It must return all data of one e-mail address as XLSX and must write `pii_export` with that address as `target_id`.
