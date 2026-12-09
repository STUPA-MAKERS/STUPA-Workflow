---
id: "003332"
title: The form fields of an upload are stored and shown
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The form fields of an upload are stored and shown

The platform must store the list `fields` of the answer of the read (rule 000041 of STUPA-MAKERS/templates) with the version of the upload (spec 003307). If that version is the current version, the detail of the document (spec 003345) must show each text field and each choice field of this list that has a value: the text, or the options with a cross. The detail must not show a signature field of this list, because the platform cannot check a digital signature. The label of a field must be the label that the stored data of the document has at the path of the field (spec 003334). Without such a label, the detail must show the path. A document from an upload of an empty form (spec 003366) has no stored data. For it, the label must come from the revision of the version (spec 003373). The platform must not change a document, an element or a dataset with these values. These fields are the fields that a person filled on a computer. The fields that a person filled by hand come from the examination of the scan (spec 003384, 003385).

Reason: A person who filled the PDF on a computer typed values that the platform does not have. The detail shows them without the PDF. They are the text of a person and no content that the platform signed.

Test: An integration test uploads a PDF whose stub answer has a text field with a value, an empty field and a signature field with `true`. The detail shows one field, with the label of its row. The data of the document did not change.
