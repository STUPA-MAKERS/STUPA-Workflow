---
id: "003310"
title: The admin page maps the fields of a document type to the data of the platform
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-08
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The admin page maps the fields of a document type to the data of the platform

The page /admin/documents (right `admin.documents`) must list the document types of the catalog (spec 003305). For each type with a recommended content, an admin must be able to choose the kind of source element and to set a source (spec 003312) for each value of the recommended content: the value of each field of a section `fields`, the value of each row of a section `sums`, the body of a section `text`, and the name of each signature field. For a section `table`, the admin must set one source that gives the list of rows and, for each column, a source in one entry of that list. The page must show each value with the title of its section and its label. A value without a source keeps the value of the recommended content, or stays empty. The platform must store the mapping per type and edition, and must fill a document of the type with the sections, labels and signature fields of the recommended content.

Reason: Each installation has its own data, so the link between the fields of a template and the data is configuration and not code. The recommended content gives each value its label, so the admin maps "Angaben › Ort" and not a raw key.

Test: A backend unit test stores a mapping for a type, fills a field value, a table with two rows and a signature name from an Antrag, and keeps the labels of the recommended content.
