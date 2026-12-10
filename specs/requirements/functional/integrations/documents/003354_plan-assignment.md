---
id: "003354"
title: The Haushaltsplan has an assignment for its documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# The Haushaltsplan has an assignment for its documents

On the page /admin/documents, an admin must be able to set one assignment "Haushaltsplan": an ID, an edition and a title with the limits of (spec 003311). The document of a version of a Haushaltsplan (spec 003355) must have the ID, the edition and the title of this assignment. Without it, the dataset must have no ID and no edition, and `data.title` must be the title of the plan, cut at 40 characters with `…`. The assignment must show only while the feature `Budget` is on.

Reason: A Haushaltsplan is one paper with one number per installation. Its content comes from the plan, so the assignment holds only the three texts.

Test: A backend unit test builds the dataset of a plan version with the assignment and reads its ID and title. Without the assignment it finds no `type` and the cut title of the plan.
