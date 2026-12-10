---
id: "003369"
title: Each saved change of a document type makes a revision
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# Each saved change of a document type makes a revision

A revision is one saved state of a document type (spec 003368). It must hold the ID, the edition and the title of the type. It must hold the sections and the signature fields of a document form (spec 003340, 003341) and of the protocol (spec 003349, 003350). The platform must make the first revision with the type. Each save that changes one of these values must make a new revision. A save without a change must make none. The switch of a form to active or not active must make none, and the delete of a type must make none. A change of the form of an Antragsart is no change of its document type and must make none. Each revision must have a UUID, the Revision UUID, and a number from 1 in its type. A revision must not change after its save.

Reason: The symbol of a paper names the revision that the paper shows (spec 003328). With it the platform knows the edition, the labels and the texts of an old paper, also after many changes of its form. The form of an Antragsart has versions of its own (spec 000289).

Test: A backend unit test makes a document form and reads revision 1. It changes a label and reads revision 2 with a new UUID. It saves again without a change and switches the form to not active, and it still reads revision 2 as the newest. Revision 1 still has the old label.
