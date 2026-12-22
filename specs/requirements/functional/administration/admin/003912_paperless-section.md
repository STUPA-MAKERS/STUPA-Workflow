---
id: "003912"
title: "The section Paperless has the pages Einstellungen and Abgelehnte Scans"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
tests:
  - "frontend/src/app/pages/admin/paperless/paperless-refused.component.spec.ts:PaperlessRefusedComponent (spec 003912, 003473)"
implementation:
  - frontend/src/app/pages/admin/paperless/paperless-refused.component.ts
  - frontend/src/app/pages/admin/paperless/paperless.component.ts
scope:
  - frontend/src/app/
---

# The section Paperless has the pages Einstellungen and Abgelehnte Scans

While the feature `paperless` is on, the list of the administration must have the section "Paperless" directly after the section "Kommunikation", in place of the entry "Paperless". The section must hold these entries in this order:

| Entry | Address | Page |
| --- | --- | --- |
| Einstellungen | `/admin/paperless` | The connection (spec 002511), the insert, the import with its fields and its last run (spec 003473), and the test of the connection |
| Abgelehnte Scans | `/admin/paperless/refused` | The list of the refused scans of the import (spec 003473) |

Each entry must need the permission `admin.paperless`. The page "Abgelehnte Scans" must show the empty state while the import refused no scan.

Reason: The page "Paperless" held its settings and a list that grows (spec 003910).

Test: A frontend unit test opens `/admin` with `admin.paperless` and finds the section "Paperless" with the two entries. It finds the refused scans only on `/admin/paperless/refused`.
