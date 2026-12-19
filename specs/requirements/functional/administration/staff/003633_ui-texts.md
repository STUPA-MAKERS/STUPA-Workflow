---
id: "003633"
title: "Each text of the feature is a UI text in German and English"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - backend/app/modules/translations
  - frontend/src/app/
---

# Each text of the feature is a UI text in German and English

Each label, heading, state name, action name and accessible name of the feature must be a UI text of the built-in catalogue in German and in English, so the page of the translations can change it (spec 003700). This holds for the name of the feature, the levels, the options of the selection, the names of the lists, the actions and the dialogs of the page (spec 003632, 003637, 003638, 003639, 003640, 003641, 003642, 003643, 003644, 003645, 003646, 003647), the sections of the sub page (spec 003646) and the sections of the settings page (spec 003636), the names of the states of a request, an absence and a month, the text for absent of (spec 003626), the texts of the month record and the headings of the export. The name of the feature must be "Personal" in German and "Staff" in English. The names of the four keys of (spec 003601) must be UI texts as in (spec 003017):

| Key | German | English |
| --- | --- | --- |
| `org.staff.absence.view` | Abwesenheiten der Beschäftigten sehen | View staff absences |
| `org.staff.approve` | Abwesenheiten genehmigen und Monate abzeichnen | Approve absences and sign off months |
| `org.staff.manage` | Personal verwalten | Manage staff |
| `org.admin.staff.manage` | Personal einstellen | Set up staff |

The names of the three preset kinds of (spec 003610) must be "Urlaub", "Zeitausgleich" and "Krankheit" in German and "Vacation", "Time off" and "Sickness" in English. No rule of the feature must fix a different text. A hint text must come only from the settings (spec 003609).

Reason: A text in the code binds the platform to one language and one organisation. The catalogue lets each organisation use its own words.

Test: A backend unit test finds each UI text key of the feature in both catalogue files with a non-empty text. The test of (spec 003017) finds the names of the four keys.
