---
id: "003427"
title: A chosen element becomes its number and title with a link to it
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/modules/document_store
  - frontend/src/app/pages/documents
---

# A chosen element becomes its number and title with a link to it

When the backend builds `data` (spec 003344), it must find the chosen element of a row of the kind `element` (spec 003425) by its kind and its id. It must check that the person may read the element, with the read rule of the link kind. If the element does not exist, or the person may not read it, the backend must answer 422 with the path of the value, and the same answer for both cases.

The value in `data` must be the object of a value with a link of the form language (STUPA-MAKERS/templates). Its text must be the number and the title of the element, for example `A-7K3QX9MD Tischkauf`. Its link must be the address of the element in the platform, from the public address of the platform. An empty row must be `null`.

The version of the document (spec 003334) must also store the kind and the id of each chosen element, by the path of its value. A later change of the title of the element, or a delete of the element, must not change a stored version or its PDF.

Reason: The number finds the element again on paper, and the link opens it from the PDF. The backend reads the title itself, so a person cannot write a false title or a false link. The document is a record of the day on which it was made.

Test: A backend unit test builds `data` with a chosen Antrag and finds its number, its title and its address in the value. It renames the Antrag and finds the old title in the stored version. An integration test chooses an Antrag that the person may not read and gets 422.
