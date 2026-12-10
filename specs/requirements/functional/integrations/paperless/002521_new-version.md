---
id: "002521"
title: A new current version becomes a new Paperless document
kind: functional
status: removed
owner: frederikbeimgraben
updated: 2026-12-09
scope:
  - backend/app/
  - frontend/src/app/
---

# A new current version becomes a new Paperless document

When a document that has a filed version gets a new current version that the platform files, the platform must file that version as a new Paperless document. It must give the Paperless document of the version before it the tag `Ersetzt`. When a person makes an earlier version the current one (spec 003309) and that version is filed, the platform must upload nothing. It must remove the tag `Ersetzt` from the Paperless document of that version and give the tag to the Paperless document of the version that was current. If the earlier version is not filed, the platform must file it as a new version.

Reason: A protocol can go back to the draft and become final again. The archive must show which document is in force, and no version must be there two times.

Test: A unit test finalizes a protocol two times and expects two Paperless documents for each variant and the tag on the first. It then makes version 1 of the document `internal` the current one and expects no upload and the tag on the second.
