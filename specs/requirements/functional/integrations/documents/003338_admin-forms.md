---
id: "003338"
title: The page /admin/documents holds the document forms
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# The page /admin/documents holds the document forms

The page /admin/documents (right `org.admin.doc_template.manage`) must list the document forms, each with its ID, its edition and its title. An admin must be able to make a form, to open a form in an editor, to switch a form to active or not active, and to delete a form. The list must not show a deleted form (spec 003372). The tab Dokumente must offer only an active form (spec 003343). The routes of the document forms must be under `/api/admin/documents/forms`.

Reason: Each installation has its own paper forms, so they are configuration and not code. One list with an editor keeps each form a record of its own.

Test: An integration test makes a form as an admin and reads it in the list. A person without `org.admin.doc_template.manage` gets 403. A frontend unit test finds a form that is not active in the admin list and not in the dialog of the tab.
