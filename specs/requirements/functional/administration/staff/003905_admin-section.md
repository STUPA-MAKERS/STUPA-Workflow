---
id: "003905"
title: "The administration has a section Personal with four pages"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-22
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The administration has a section Personal with four pages

While the feature is on, the list of the administration must have one section "Personal" directly after the section "Personen und Rechte". The section must hold these entries in this order, and the administration must have no other entry of the feature:

| Entry | Address | Permission | Page |
| --- | --- | --- | --- |
| Beschäftigte | `/admin/employments` | `org.staff.manage` | The list of the employments (spec 003646) |
| Abwesenheitsarten | `/admin/absence-kinds` | `org.admin.staff.manage` | The list of the absence kinds (spec 003906) |
| Freie Tage | `/admin/free-days` | `org.admin.staff.manage` | The list of the free days (spec 003907) |
| Regeln und Hinweistexte | `/admin/staff-rules` | `org.admin.staff.manage` | The limits and the hint texts (spec 003636) |

Each entry must be an ordinary entry of the list with an icon, a title and one line of description. A person must see only the entries of the permissions that the person holds, and the section must not show without an entry. A holder of only `org.staff.manage` must see the administration in the navigation. While the feature is off, the section must not show and each of the four addresses must show the page for a missing element (spec 003600). The address `/admin/staff` must not exist.

A page of the administration must not hold more than one list that grows. For that reason each list of the feature has a page of its own, and the section of the list joins these pages.

Reason: One page with all settings of the feature held two lists that grow and two groups of fields, so a person did not find a part fast. A section of the list shows all parts of the feature at one place, and each page has one subject.

Test: A frontend unit test opens `/admin` as a holder of the two permissions and finds the section "Personal" after "Personen und Rechte" with the four entries in this order. As a holder of only `org.staff.manage` it finds only the entry "Beschäftigte". With the feature off it finds no section.
