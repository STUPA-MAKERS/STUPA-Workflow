---
id: "003372"
title: The platform keeps a deleted document type and its revisions
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# The platform keeps a deleted document type and its revisions

The delete of a document form (spec 003338) must mark its document type as deleted. The delete of an Antragsart must mark its document type in the same way. The platform must not delete the row of a type. It must keep the Type UUID and each revision of a deleted type. A deleted type must show in no list of the admin page and in no dialog. A new PDF must not use it. The ID of a deleted form must be free for a new form, and the new form must get a new Type UUID.

Reason: A paper of a deleted form can still be in a folder and can come back as a scan (spec 003307, 003366). The platform must then still know its type, its revision and its edition. The revisions hold configuration and no personal data, so no erasure needs their delete.

Test: An integration test deletes a document form with two revisions. It does not find the form in the admin list. It finds the type with its mark and the two revisions in the database. It makes a new form with the same ID and reads a different Type UUID.
