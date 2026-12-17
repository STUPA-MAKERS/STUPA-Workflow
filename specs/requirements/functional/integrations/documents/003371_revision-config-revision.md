---
id: "003371"
title: A revision of a document type is a config revision
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/document_store
  - backend/app/modules/config_revision
---

# A revision of a document type is a config revision

The platform must store each revision of a document type (spec 003369) as a config revision with the entity type `document_type`. The entity of the config revision must be the Type UUID (spec 003368). The Revision UUID must be the id of the config revision, and the number of the revision must be its version. The snapshot must hold the values of the revision. No route must change or delete a revision (spec 000072). Each new revision must write an audit entry, as each config change does (spec 003314). A revert of a change of a document type (spec 000163) must need the right `org.admin.doc_template.manage`. It must write a new revision (spec 000383).

Reason: The platform already has one store for the saved states of a configuration. The database refuses a change and a delete of its rows, so a revision that a paper names cannot leave. A second table would need the same rules again. A document type holds labels and texts of an admin and no personal data (spec 000384).

Test: A backend unit test saves a document form two times with a change. It reads two config revisions of the entity type `document_type` whose ids are the two Revision UUIDs. An UPDATE of one of the rows fails. A revert of the second change writes revision 3 with the values of revision 1.
