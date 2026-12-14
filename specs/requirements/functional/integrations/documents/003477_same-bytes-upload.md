---
id: "003477"
title: An upload with the bytes of an existing version adds no version
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
---

# An upload with the bytes of an existing version adds no version

An upload (spec 003307) can have the SHA-256 of the file of a version of a document. Then the platform must add no version and write no audit entry. The answer must name that document as not new, and the page must open it.

Reason: The same rule applies to the scan import (spec 003468). A second version with the same bytes tells nothing new.

Test: An integration test uploads a PDF twice. It reads one uploaded version, and the second answer names the same document. A frontend unit test opens that document after the second upload.
