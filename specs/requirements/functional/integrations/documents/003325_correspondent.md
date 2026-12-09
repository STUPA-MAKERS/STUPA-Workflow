---
id: "003325"
title: The correspondent of a document is the Gremium of its element
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# The correspondent of a document is the Gremium of its element

The correspondent of a document of an element must be the name of the Gremium of the element. It must be empty when the element has no Gremium. A document from a document form (spec 003343, 003366) must have no correspondent. The dataset of such a document must have `correspondent` = `null`. No route must set the correspondent of a document.

Reason: The correspondent is the person or the body under which an archive files the paper (rule 000029 of STUPA-MAKERS/templates). For an element this is its Gremium. A document form shows no element, and the platform does not know whom the paper names. A text that a person types for each paper would not be a stable name for an archive.

Test: A backend unit test makes the document of a protocol and reads the name of its Gremium as the correspondent. A document of a Haushaltsplan without a Gremium has none. A document from a document form has none, and its dataset has `correspondent` = `null`. A PATCH that names a correspondent gets 422.
