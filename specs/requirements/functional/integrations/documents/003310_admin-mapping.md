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

The page /admin/documents (right `admin.documents`) must list the document types of the catalog (spec 003305). For each type, an admin must be able to choose the kind of source element and to set, for each field of its `schema.json`, an expression (spec 003312) that reads the value from the source. The platform must store the mapping per type and edition.

Reason: Each installation has its own data, so the link between the fields of a template and the data is configuration and not code.

Test: A backend unit test stores a mapping for a type and fills its fields from an Antrag.
