---
id: "003376"
title: A version of the rerender job is not filed
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A version of the rerender job is not filed

The platform must not file a version that the rerender job made (spec 003362). The Paperless document of the version before it must keep its state and must not get the tag `Ersetzt`.

Reason: The version has the content of a PDF that the archive already holds, only in a new look. A second copy of each old document would double the archive in one night.

Test: An integration test runs the rerender job on a filed protocol and expects no job and no tag `Ersetzt`.
