---
id: "003302"
title: A document is an element with a number
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A document is an element with a number

A document must be an element of its own (table `document`). Its number must be `D-` and eight random characters of the alphabet of (spec 002855). The number must be unique and must not change. A document must store its format (`form` or `minutes`), its ID and its edition (rule 000029 of STUPA-MAKERS/templates), its title (spec 003324), its correspondent (spec 003325) and its versions (spec 003309). A document without an assignment must store no ID and no edition.

Reason: People list, link and find a document like a Bestellung, so it needs its own row and number. The ID and the edition are texts of the platform, because the service knows no document type.

Test: A backend unit test creates a document and reads the number with the pattern `^D-[2-9A-HJKMNP-Z]{8}$`. A second test makes the document of an Antrag without an assignment and reads no ID and no edition.
