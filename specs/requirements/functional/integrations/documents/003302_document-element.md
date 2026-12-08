---
id: "003302"
title: A document is an element with a number
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A document is an element with a number

A document must be an element of its own (table `document`) with the number `D-` and eight random characters of the alphabet of (spec 002855). A document must store its document type and edition (spec github.com/STUPA-MAKERS/templates:000001, 000002), its title, its correspondent, its dataset (spec github.com/STUPA-MAKERS/templates:000029), the state of its signature, its current PDF and the person and time of each change. The title must be the title of the type in the catalog (spec 003305), unless a person changes it.

Reason: A document is created, linked, replaced and searched like a Bestellung or an Event, so it needs its own row and number.

Test: A backend unit test creates a document and reads the number with the pattern `^D-[2-9A-HJKMNP-Z]{8}$`.
