---
id: "003324"
title: The title of a document names its element or its form
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
---

# The title of a document names its element or its form

The title of a document of an element (spec 003335) must be the name of the element as the platform shows it in a list. The platform must write this title again at each render. The title of a document from a document form (spec 003343, 003366) must be the title in the revision of its first version (spec 003373), until a person with `org.document.manage` changes it. The title of a document is not the title in the PDF: the header of the PDF shows `data.title`.

Reason: A title that names the element tells two protocols apart in the list and in the search. The header of a PDF has only 40 characters, so the two titles differ.

Test: A backend unit test makes the document of a protocol and reads the name of the Sitzung as its title. It renames the Sitzung, renders again and reads the new name. A document from a document form has the title of the form.
