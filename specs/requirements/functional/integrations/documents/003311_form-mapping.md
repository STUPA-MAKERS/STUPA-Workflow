---
id: "003311"
title: An Antragsart has an assignment for its documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An Antragsart has an assignment for its documents

The page /admin/documents (right `org.admin.doc_template.manage`) must list the Antragsarten. For each Antragsart, an admin must be able to set an assignment: an ID of 1 to 40 characters, an edition of 1 to 20 characters and a title of 1 to 40 characters, each in one line. An Antragsart has one document type (spec 003368). The assignment is the three texts of this type, and each saved change of them makes a revision (spec 003369). The document of an Antrag (spec 003346) must have the ID, the edition and the title of the assignment of its Antragsart. Without an assignment, the document must have no ID and no edition. The assignment must not change the content of the document.

Reason: Each Antragsart is one paper form with its own name and number. The form of the Antragsart already defines the content, so the assignment needs no second definition of it.

Test: A backend unit test stores an assignment for an Antragsart and builds the dataset of an Antrag. It reads the ID in `type`, the edition in `version` and the title in `data.title`. A second test builds the dataset for an Antragsart without an assignment and finds no `type`. An ID of 41 characters gets 422.
