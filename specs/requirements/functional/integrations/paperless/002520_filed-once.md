---
id: "002520"
title: A version or an attachment is filed only once
kind: functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-09
scope:
  - backend/app/
  - frontend/src/app/
---

# A version or an attachment is filed only once

The platform must store the number of the Paperless document for each version of a document and for each attachment that it files. The platform must not file a version or an attachment that has a stored number or an open job.

Reason: A retry or a second event must not make a second document of the same file.

Test: A unit test runs the filing job two times for one version and expects one upload.
