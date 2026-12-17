---
id: "003623"
title: "The feature has two assignments for documents"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The feature has two assignments for documents

While the features `staff` and `documents` are on, the page of the document assignments must have two assignments with the limits of (spec 003311): one for the request of an absence and one for the month record. A person with the permission of that page sets them. The document of a request (spec 003612) and the month record (spec 003624) must have the ID, the edition and the title of their assignment. Without the assignment for the request, an approval must make no document. Without the assignment for the month record, the month record must be a document without an ID and without an edition.

Reason: Each organisation has its own form numbers. The request in the platform is complete without a document, but the month record is the proof of the month.

Test: A backend unit test builds the dataset of a request with the assignment and reads its ID in `type`. Without the assignment, an approval makes no document.
