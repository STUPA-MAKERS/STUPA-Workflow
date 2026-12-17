---
id: "003317"
title: A protocol and a Haushaltsplan are link kinds
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/todos
  - backend/app/modules/protocol
  - backend/app/modules/budget
  - backend/app/modules/graph
  - frontend/src/app/
---

# A protocol and a Haushaltsplan are link kinds

A link (spec 001400) must be able to have a protocol and a version of a Haushaltsplan as an end. The kind of a protocol must be `protocol` with the name "Protokoll" and must stand after the TOP in the order of the kinds. The kind of a plan version must be `plan_version` with the name "Haushaltsplan" and must stand after the Haushalt. The read rule of a protocol must be the read of its Sitzung; the read rule of a plan version must be the read of its Haushalt (spec 000890). The change right for (spec 001404) must be the change right of the Sitzung for a protocol and `org.finance.budget.configure` for a plan version. The picker of a link must find both kinds, and the graph must show them. The delete of a protocol or a plan version must delete its links (spec 001402).

Reason: A protocol or a version of a Haushaltsplan belongs to a card or to a TOP, like each other element. Each of them is also the element of a document (spec 003303).

Test: A backend unit test links a protocol and a plan version to a card, refuses the link with read rights only, and deletes the protocol with its links.
