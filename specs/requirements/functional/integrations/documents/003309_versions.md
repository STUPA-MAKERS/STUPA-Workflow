---
id: "003309"
title: Each PDF of a document is a version
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Each PDF of a document is a version

Each PDF of a document must be a version. A version must have a number from 1, its origin (`generated` or `uploaded`), its size, the person and the time. A version that the platform made for an action without a person must name no person. A render (spec 003306) and an upload (spec 003307) must add a version and make it the current one. The platform must keep each earlier version. A person who can read the document (spec 003304) must be able to download each version. A person with `org.document.manage` must be able to make an earlier version the current one. This must move the mark of the current version and must add no version. The state of the signature of a generated version must be `signed`.

Reason: A scan can be wrong or hard to read, and the generated PDF is the proof of the content. The state `signed` says that the platform made the signature and that nobody examined it, which `valid` would claim.

Test: An integration test renders a document, changes its content and renders it again, uploads a scan and reads three versions. It downloads the first version and makes it the current one. It still reads three versions.
