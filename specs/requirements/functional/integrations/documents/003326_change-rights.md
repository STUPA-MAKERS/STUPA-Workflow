---
id: "003326"
title: Who can change a document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
---

# Who can change a document

A person must have the right `org.document.manage` for each of these actions: make a document from a document form (spec 003343), print a document form empty (spec 003365), upload a PDF (spec 003307), change the title of a document, make an earlier version the current one (spec 003309), delete a document without an element (spec 003359). To make the document of an element, a person must have the right of the action on that element (spec 003335). `org.document.manage` must not be necessary for it. To delete a document that an erasure names, a person must have the right `org.privacy.erase` (spec 003367).

Reason: A document of an element follows its element, so the right of the element decides. Each other change is work on the store of the documents and needs its own right. The delete after an erasure is a part of the erasure, so it has the right of the erasure.

Test: A backend unit test gets 403 for an upload without `org.document.manage`. A person who can finalize a protocol and has no `org.document.manage` finalizes it and reads its document.
