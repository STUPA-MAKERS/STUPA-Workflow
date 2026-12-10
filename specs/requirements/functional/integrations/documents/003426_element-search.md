---
id: "003426"
title: The dialog searches the elements that the person may read
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/modules/document_store
  - frontend/src/app/pages/documents
---

# The dialog searches the elements that the person may read

The dialog of a document form (spec 003343) must show a row of the kind `element` (spec 003425) as a `lookup` field of the kit (spec github.com/STUPA-MAKERS/ui-kit:003421), with the label of the row. The search of the field must use the search of the link targets `GET /api/links/targets` (spec 001408) (spec 001409) with the kinds of the row. The field must offer only the elements that the person may read. An option must show the number and the title of the element. The value that the dialog sends must be the kind and the id of the chosen element, and no title.

Reason: The search of the link targets exists and already checks the read right of each kind. Thus the field shows the same elements that the person can link, and the permissions follow the person.

Test: A frontend unit test types a query in a row with the kind `application` and finds a request to the link targets with this kind. An integration test searches as a person without the read right of an Antrag and does not find it.
