---
id: "003309"
title: A replaced PDF stays as an earlier version
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A replaced PDF stays as an earlier version

When an upload replaces the PDF of a document (spec 003307), the platform must keep the earlier PDF and its facts as an earlier version. A person who sees the document must be able to download each version. A person with `document.manage` must be able to make an earlier version the current one again.

Reason: A scan can be wrong or hard to read, and the generated PDF is the proof of the original content.

Test: An integration test replaces a document, downloads the first version and restores it.
