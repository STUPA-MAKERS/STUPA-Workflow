---
id: "003335"
title: A document of an element is made by an action on the element
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A document of an element is made by an action on the element

A document that shows an element must be made only by an action of that element:

| Element | Action | Right |
| --- | --- | --- |
| Antrag | "Als PDF öffnen" (spec 000880), for a person to whom the detail page shows each field | The read of the Antrag. |
| Protocol | The finalize of the protocol | The right to finalize it. |
| Version of a Haushaltsplan | The PDF export of the version (spec 000875) | The read of the plan. |

The document must have `from` = the element (spec 003303). Its ID, its edition and its title in the PDF must come from the assignment of the element (spec 003311, 003348, 003354). The platform must also make the document of an Antrag or of a version of a Haushaltsplan when it files the element in Paperless and no document exists (spec 003375). The tab Dokumente and the routes under `/api/documents` must not make a document with `from`.

Reason: The element holds the data and the read rule of its document. A second way to make the same document, with a source that a person chooses, would give two truths.

Test: An integration test with a stub service uses the action of an Antrag and reads one document with `from` = the Antrag. `POST /api/documents` with a `from` in the body gets 422.
