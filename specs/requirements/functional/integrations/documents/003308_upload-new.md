---
id: "003308"
title: An upload without a document becomes a new document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An upload without a document becomes a new document

If the answer of the read (spec 003307) names no document of the platform, the upload must become a new document. If its `uri` is the address of another element of the platform, that element must become `from` (spec 003303). Otherwise the document must have no `from` and must show as unassigned in the tab (spec 003313), until a person sets `from` or a link.

Reason: A paper form filled by hand also belongs to its element.

Test: An integration test uploads a PDF whose stub answer has the address of an Antrag and reads a new document with `from` = that Antrag; a second upload without `uri` shows as unassigned.
