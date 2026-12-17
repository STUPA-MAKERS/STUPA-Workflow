---
id: "003360"
title: A document is a link kind
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/todos
  - backend/app/modules/graph
  - frontend/src/app/
---

# A document is a link kind

A link (spec 001400) must be able to have a document as an end. The kind must be `document` with the name "Dokument". It must stand after the Paperless document in the sequence of the kinds. The read rule of the kind must be (spec 003304). The change right for (spec 001404) must be `org.document.manage`. The picker of a link must find a document, and the graph must show it. A link must give no read right for the document and must not change its content or its `from` (spec 003303).

Reason: A cash form belongs to its Buchung, and a person must find it there. A link is a relation and no source, so it does not make a document of an element.

Test: A backend unit test links a document from a document form to a Bestellung and refuses the link for a person without `org.document.manage`. A person who reads the Bestellung and not the document sees "kein Zugriff" for the link.
