---
id: "003615"
title: "Sickness is entered by the administration and has no diagnosis"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Sickness is entered by the administration and has no diagnosis

A holder of `staff.manage` must enter an absence of a kind without "braucht Genehmigung". For the effect `ist_equals_soll`, the absence must have only the mark "AU liegt vor". The platform must store no diagnosis, no cause and no file for it. When an absence with `ist_equals_soll` and the mark "AU liegt vor" covers a day of an approved `vacation` absence, the vacation day must go back to the remaining vacation, and the history of the vacation must show it.

Reason: A sickness is health data. § 9 BUrlG gives back the vacation days of a sickness with a certificate.

Test: A backend unit test enters a sickness with AU over 2 days of an approved vacation and finds 2 days back. The API has no field for a diagnosis or a file.
