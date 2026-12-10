---
id: "003336"
title: An element has one document for each variant
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# An element has one document for each variant

One element must have at most one document for each variant. A protocol has the variants `internal` and `public` (spec 003352). An Antrag and a version of a Haushaltsplan have one document without a variant. A new use of the action (spec 003335) must add a version to that document (spec 003309) and must not make a second document. The database must refuse a second document with the same `from` and the same variant.

Reason: A paper that comes back as a scan must find one document. Two renders at the same time must not make two rows, so the database holds the rule and not only the code.

Test: An integration test uses the action of an Antrag two times with a change between them and reads one document with two versions. A unit test inserts a second row with the same `from` and variant and gets an integrity error.
