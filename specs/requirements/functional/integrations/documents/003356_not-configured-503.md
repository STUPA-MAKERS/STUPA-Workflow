---
id: "003356"
title: A PDF action answers 503 without the document service
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A PDF action answers 503 without the document service

While the documents are not configured (spec 003299), each route that makes a PDF must answer 503 `documents_not_configured`. The platform must then show no action of such a route. A route that reads a stored PDF must work without the service and without the configuration. A page of an element must show without the service.

Reason: A person must see why there is no PDF. A page must not fail because a service outside the platform is away (spec 000176). A stored PDF is in the object storage and needs no service.

Test: An integration test without the three values gets `documents_not_configured` from the PDF route of an Antrag. It downloads a stored version of a document. A frontend unit test finds no action "Als PDF öffnen" while the documents are not configured.
