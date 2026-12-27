---
id: "003914"
title: "The section Übersetzungen has the pages Sprachen and Oberflächentexte"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-27
tests:
  - "frontend/src/app/pages/admin/translations/translations.component.spec.ts:AdminTranslationsComponent"
implementation:
  - frontend/src/app/pages/admin/translations/translations.component.ts
scope:
  - frontend/src/app/
---

# The section Übersetzungen has the pages Sprachen and Oberflächentexte

The list of the administration must have the section "Übersetzungen" directly after the section "Erscheinungsbild", in place of the entry "Übersetzungen". The section must hold these entries in this order:

| Entry | Address | Page |
| --- | --- | --- |
| Sprachen | `/admin/translations/languages` | The list of the UI languages, with the action to add a language |
| Oberflächentexte | `/admin/translations` | The list of the UI texts, with their search and filters |

Each entry must need the permission `admin.translations`.

Reason: The page "Übersetzungen" held two lists that grow (spec 003910).

Test: A frontend unit test opens `/admin` with `admin.translations` and finds the section "Übersetzungen" after "Erscheinungsbild" with the two entries. It opens each address and finds one list only.
