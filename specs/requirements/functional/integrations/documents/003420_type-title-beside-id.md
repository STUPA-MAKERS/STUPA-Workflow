---
id: "003420"
title: The title of a document type shows beside its ID
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/documents
  - frontend/src/app/pages/admin/documents
  - mcp/
---

# The title of a document type shows beside its ID

Where the platform shows the ID of a document type (spec 003339, 003311), it must show the title of the type with it, as `<title> (<ID>)`. This applies to the field "Typ" in the detail of a document (spec 003345), to the row of a document in the list of the tab Dokumente (spec 003313), to a link to a document, to the dialog that chooses a document form (spec 003343) and to the list of the assignments on the page /admin/documents. A document must show the title that its type has at the time of the read. Without a title, and for a document without a type, the platform must show only the ID. The platform must not add a value to the document type for this.

Reason: The ID is a short code of the installation, and a person who does not know the code cannot read it. Each document type already has a title, so it needs no second name.

Test: A frontend unit test shows a document of a type with the title `Ausgabe Handkasse` and the ID `VS-FIN-KAS-01` and finds `Ausgabe Handkasse (VS-FIN-KAS-01)` in the facts and in the row. It finds only the ID for a document without a type title. A backend test changes the title of a form and reads the new title at an old document of the form.
