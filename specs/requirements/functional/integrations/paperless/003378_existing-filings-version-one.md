---
id: "003378"
title: An existing filing belongs to the first version of its document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/migrations/
  - backend/app/
---

# An existing filing belongs to the first version of its document

The migration that makes the documents of the existing protocols, Anträge and Haushaltspläne must bind each existing filing of such an element to the version of its document that holds the filed PDF. The platform must then not file that version again (spec 002520), also not in the backfill (spec 002530).

Reason: The archive already holds these PDFs. A second copy of each one would help nobody.

Test: An integration test runs the migration on a final protocol with a filed PDF. It reads the filing bound to version 1 of the document `internal` and expects no job from the backfill.
