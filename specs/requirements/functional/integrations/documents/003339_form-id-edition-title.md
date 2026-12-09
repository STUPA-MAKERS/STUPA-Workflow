---
id: "003339"
title: A document form has an ID, an edition and a title
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# A document form has an ID, an edition and a title

A document form must have an ID of 1 to 40 characters, an edition of 1 to 20 characters and a title of 1 to 40 characters, each in one line. The admin types the three texts. Two document forms that are not deleted must not have the same ID. The three texts are values of each revision of the form (spec 003369, 003370). A document from the form (spec 003343) must get the ID in `type`, the edition in `version` and the title in `data.title` of its dataset. The code of the platform must hold no ID, no edition and no title of a form.

Reason: The footer and the symbol of each page show the ID and the edition (rule 000029 of STUPA-MAKERS/templates). The service knows no document type, so the installation names its forms. The limits are the limits of the dataset.

Test: A backend unit test stores a form and gets 422 for an ID of 41 characters, for a title of 41 characters and for a second form with the same ID. A unit test finds no document ID in `backend/app` with a search for the old constants.
