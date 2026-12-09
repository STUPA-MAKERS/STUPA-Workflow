---
id: "002519"
title: A filed document carries title, type, correspondent, Gremium, number and link
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_a_final_protocol_is_filed_once_in_both_variants"
  - "backend/tests/unit/modules/paperless/test_client.py:test_set_link_keeps_the_other_custom_fields"
implementation:
  - backend/app/modules/paperless_filing/files.py
  - backend/app/modules/paperless_filing/runner.py
scope:
  - backend/app/
  - frontend/src/app/
---

# A filed document carries title, type, correspondent, Gremium, number and link

The platform must give each document that it files these data:

- the title of the element, or the title of the document (spec 003324) for a document without `from`,
- the date of the event that filed it,
- the document type `Protokoll`, `Antrag` or `Haushaltsplan`, or the title of the document form (spec 003339) of the revision of the version (spec 003373) for a document without `from`,
- the correspondent of the document (spec 003325), when it has one,
- one tag with the name of the Gremium, when the element has a Gremium; a document without `from` gets no such tag,
- the custom field `Dokumentnummer` with the number of the document (spec 003302),
- the custom field `Plattform` with the URL of the element in the platform, or the URL of the document (spec 003345) for a document without `from`.

The platform must create a document type, a correspondent, a tag or a custom field that Paperless does not have. The platform must not store the number of the version in Paperless.

Reason: A person in Paperless must find a document by its kind, its Gremium and the number on the paper, and must reach its element or its document in the platform with one click. The correspondent is the body under which an archive files the paper (spec 003325).

Test: A unit test of the filing job expects these data in the request to Paperless, for a protocol and for a document from a document form.
