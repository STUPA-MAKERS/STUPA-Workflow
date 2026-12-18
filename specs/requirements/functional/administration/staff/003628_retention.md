---
id: "003628"
title: "The worker deletes old data after a time limit"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The worker deletes old data after a time limit

The worker must delete the time entries, the absences, the requests, the months, the corrections and the documents of the feature of a calendar year when the time limit after the end of that year is over. The settings of the feature must hold the time limit in years. The preset must be 2 years, and the limit must be at least 1 year. A holder of `org.admin.staff.manage` must be able to change it. Before the delete, the worker must store the balances at the end of the deleted year as start values (spec 003618). When the employment ended and each of its years is deleted, the worker must delete the employment too.

Reason: German law asks for 2 years (§ 16 ArbZG, § 17 MiLoG). Old data must not stay longer than needed, and a different law of a different place can ask for more, so the limit is a setting.

Test: A backend unit test runs the worker at the start of 2029 with the limit 2 and finds no entry of 2026 and start values at 1 January 2027.
