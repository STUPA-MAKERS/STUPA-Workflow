---
id: "003373"
title: Each version of a document names its revision
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# Each version of a document names its revision

Each version of a document (spec 003309) must store one revision of a document type (spec 003369). A generated version must store the newest revision of its type at the time of the render. Its dataset must have the ID, the edition, the title and each other value of that revision. An uploaded version must store the revision `r` of its `metadata` (spec 003307, 003366). The ID and the edition of a document (spec 003302) must be those of the revision of its current version. A version from before this rule must have no revision.

Reason: The revision says for each PDF which state of the configuration it shows. The detail shows its edition (spec 003345), the platform matches an upload with it (spec 003330), and the labels of a scan come from it (spec 003332).

Test: An integration test renders the document of an Antrag, changes the edition of the assignment and renders again. It reads the first revision at version 1, the second revision at version 2 and the new edition at the document. It makes version 1 the current one and reads the first edition at the document.
