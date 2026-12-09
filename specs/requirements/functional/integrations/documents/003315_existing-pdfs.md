---
id: "003315"
title: Each PDF of the platform comes from the document service
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - deploy/
---

# Each PDF of the platform comes from the document service

The platform must make each PDF through the document service (rule 000033 of STUPA-MAKERS/templates). This applies to the PDF of a protocol, of an Antrag and of a Haushaltsplan, to each Anlage that the platform renders for one of them, and to the PDF of a document form. The platform must hold no other renderer for a PDF.

Reason: One render path gives one look for each paper. The look is in the templates repository and not in the platform.

Test: A unit test finds no call of `typst` and no import of a library that writes PDF pages in `backend/app`. `docker compose config` lists no render service.
