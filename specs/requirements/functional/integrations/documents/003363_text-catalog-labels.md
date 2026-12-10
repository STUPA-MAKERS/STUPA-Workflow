---
id: "003363"
title: The fixed labels of a document come from the text catalog
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/documents
  - backend/app/modules/protocol
  - backend/app/modules/budget
---

# The fixed labels of a document come from the text catalog

Each text that a builder of a document of an element writes and that is not data of the element must be a text of the text catalog (spec 000336). This applies to the label of a fact, the title of a section, the head of a column and a text such as `(nicht sichtbar)`. The builder must use the default language of the platform. The code of a builder must hold no such text. A document from a document form must hold only texts of its form and of the person.

Reason: An admin changes a text of the catalog without a release. A label in the code would be an assumption about the words of one student government.

Test: A backend unit test changes the text of the label of the status in the catalog and finds the new label in the `data` of an Antrag. A lint test finds no German label in the three builder modules.
