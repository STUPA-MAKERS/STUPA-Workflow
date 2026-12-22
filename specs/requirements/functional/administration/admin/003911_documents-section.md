---
id: "003911"
title: "The section Dokumente has the pages Formulare and Zuordnungen"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
tests:
  - "frontend/src/app/pages/admin/documents/documents-admin.component.spec.ts:DocumentsAdminComponent (spec 003911)"
implementation:
  - frontend/src/app/pages/admin/documents/documents-admin.component.ts
  - frontend/src/app/app.routes.ts
scope:
  - frontend/src/app/
---

# The section Dokumente has the pages Formulare and Zuordnungen

While the feature `documents` is on, the list of the administration must have the section "Dokumente" directly after the section "Anträge", in place of the entry "Dokumente". The section must hold these entries in this order:

| Entry | Address | Page |
| --- | --- | --- |
| Formulare | `/admin/documents/forms` | The list of the document forms (spec 003338), with the action to add a form |
| Zuordnungen | `/admin/documents` | The list of the assignments of the Antragsarten, of the protocol and of the Haushaltsplan (spec 003311, 003348, 003354) |

Each entry must need the permission `admin.documents`. A form opens at `/admin/documents/forms/<id>` and an assignment at `/admin/documents/assignments/<type id>`, as before. The page of a form must lead back to `/admin/documents/forms`, and the page of an assignment to `/admin/documents`.

Reason: The page "Dokumente" held two lists that grow (spec 003910).

Test: A frontend unit test opens `/admin` with `admin.documents` and finds the section "Dokumente" after "Anträge" with the two entries. It opens each address and finds one list only.
