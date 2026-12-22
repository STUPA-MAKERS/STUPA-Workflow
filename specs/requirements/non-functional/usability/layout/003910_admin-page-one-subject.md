---
id: "003910"
title: "A page of the administration holds one subject"
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
tests:
  - "frontend/src/app/pages/admin/admin-list/admin-list.component.spec.ts:AdminListComponent (spec 001480, github.com/STUPA-MAKERS/ui-kit:001481, github.com/STUPA-MAKERS/ui-kit:000193)"
implementation:
  - frontend/src/app/pages/admin/admin-list/admin-pages.ts
  - frontend/src/app/pages/admin/admin-list/admin-list.component.ts
scope:
  - frontend/src/app/
---

# A page of the administration holds one subject

A page of the administration must be one of two kinds:

- A settings page: the fields of one subject, with the save at the bottom. Fields that belong to the same subject can stay together on the page, also in more than one group.
- A list page: one list that grows, with its rows and, where the list has one, the action to add an entry. A row can open a page of its own.

A page must not hold more than one list that grows, and a settings page must not hold a list that grows. When a subject has more than one such part, each part must be an entry of its own in the list of the administration, and one section of that list must join the entries of the subject. The section must take the place of the former entry. A section must not show without an entry that the person can open.

A new page of the administration must have the same structure, the same padding and the same column width as the existing pages of its kind.

Reason: A page with more than one list that grows, or with a list below its fields, is not clear, and a person does not find a part fast. One subject on each page and one section for each split subject make a clear pattern.

Test: A frontend unit test opens `/admin` with all permissions and expects each section of specs 003911 to 003914 with its entries in the given order. With only the permission of one entry of a section, it expects the section with that entry only.
