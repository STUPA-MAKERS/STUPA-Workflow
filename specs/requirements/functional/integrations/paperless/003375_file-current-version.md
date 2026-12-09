---
id: "003375"
title: A filing of an element files the current version of its document
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# A filing of an element files the current version of its document

When the platform files a protocol, an Antrag or a version of a Haushaltsplan (spec 002516, 003110, 002518), the file must be the current version of the document of that element (spec 003336). This applies to a generated version and to an uploaded version. The platform must not render a PDF only for Paperless. When the element has no document at that moment, the platform must make it as the action of the element does (spec 003335), with a version without a person, and file that version. The platform must never file a PDF that it does not store (spec 003337, 003347).

Reason: The archive and the platform must hold the same bytes with the same symbol. A second render would give a file that no version names. The archive must not depend on a person who pressed "Als PDF öffnen".

Test: An integration test moves an Antrag without a document into an end state. It reads one document with one version without a person and one job with the bytes of that version. A second test opens the PDF of an Antrag with a limited view and expects no job.
