---
id: "003425"
title: A document form has the value kind element
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
  - frontend/src/app/pages/admin/documents
---

# A document form has the value kind element

In the editor of a document form (spec 003340), an admin must be able to give a row of `fields` the value kind `element`. For this kind, the admin must choose one or more kinds of elements from the link kinds of the platform (spec 001400), except `paperless`, `nextcloud` and `url`. A row of the kind `element` holds exactly one element.

Reason: A form often names an element of the platform, for example the Antrag of a cash form. A row of the kind `element` lets the person choose it, and the admin decides which kinds fit the form. Paperless and Nextcloud are outside systems with their own failures and addresses. A web address (`url`) is no element of the platform: it has no number, and the person cannot find it by a search.

Test: A backend unit test stores a row of the kind `element` with the kinds `application` and `order`. It gets 422 for a row with the kind `paperless` and for a row without a kind. An e2e test sets the kind `element` with the kind `application` in the editor and reads it again.
