---
id: "003311"
title: Each form has its own mapping to a document type
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Each form has its own mapping to a document type

On the page of (spec 003310), an admin must be able to choose for each form of an Antragsart a document type and to map its fields to the answers of that form, as for a type (spec 003310). A form without a chosen type must use the type that the catalog marks as the fallback type, with all answers of the form as its `data`.

Reason: Each Antragsart can have its own printed form, and each Antrag can be printed even without one.

Test: A backend unit test fills the fallback type from an Antrag without a mapping, and a chosen type from an Antrag with a mapping.
