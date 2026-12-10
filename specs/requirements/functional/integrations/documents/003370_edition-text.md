---
id: "003370"
title: The edition of a document type is a text of its revision
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# The edition of a document type is a text of its revision

The edition of a document type is the text that an admin types (spec 003339, 003311). It is one value of a revision (spec 003369). The platform must not make, change or count an edition. It must accept a save that changes a different value of the type and keeps the edition. Thus two revisions of one type can have the same edition. The footer of a page must show the ID and the edition. Only `metadata` must hold the revision (spec 003328).

Reason: The edition is the name that people read on the paper, for example the month of the decision on a form. The owner of a form decides when a change is a new edition, and a corrected letter is none. The revision is the exact state for the platform, so it must not depend on this decision.

Test: A backend unit test changes a label of a document form and keeps its edition. It reads a new revision with the same edition. The dataset of a new document has this edition in `version` and the UUID of the new revision in `metadata`.
