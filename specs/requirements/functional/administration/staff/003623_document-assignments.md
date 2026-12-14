---
id: "003623"
title: "The feature has two assignments for documents"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The feature has two assignments for documents

On the page /admin/documents, an admin must be able to set two assignments with the limits of (spec 003311): "Abwesenheitsantrag" and "Monatsnachweis". The document of a request (spec 003612) and the month record (spec 003624) must have the ID, the edition and the title of their assignment. Without an assignment, the dataset must have no ID and no edition. The forms themselves stay on the page of the documents.

Reason: Each student government has its own form numbers, for example VS-410 and VS-411.

Test: A backend unit test builds the dataset of a request with the assignment and reads its ID in `type`.
