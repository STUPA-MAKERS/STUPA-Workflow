---
id: "003346"
title: The document of an Antrag is built from its form
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - backend/app/modules/documents
---

# The document of an Antrag is built from its form

The document of an Antrag must be a dataset of the format `form`. `data.title` must be the title of the assignment (spec 003311). Without an assignment, it must be the name of the Antragsart, cut at 40 characters with `…`. `data.date` must be the day of receipt. `data.sections` must hold these parts in this sequence, and a part without content must be absent:

1. One section `fields` with the facts: the title of the Antrag, the Antragsart, the status, the day of receipt, the applicant, the version and the names of the attached files.
2. For each section of the form of the Antragsart: one section `fields` with the shown answers that are not empty, in the sequence of the form. An answer of a Markdown field is a `markdown` value.
3. For each positions field: one section `table` with the columns position, offer and amount, and the sum of the preferred offers as its total.
4. One section `fields` with the answers that the current form does not have.
5. One section `fields` with the decision: the Gremium, the day, the result, the approved amount and the conditions.

`data.signatures` must hold the signature rows of the Antragsart (spec 003005, 003009). A field that `visibleIf` hides for this Antrag must have no row.

Reason: The form of the Antragsart is the configured content of an Antrag, so the paper follows it. Each Antrag prints in the same way, with or without an assignment.

Test: A backend unit test builds `data` of an Antrag without an assignment whose Antragsart has a name of 60 characters, a hidden field, a positions field with two offers and two signature rows. It finds the cut name as the title, no row for the hidden field, the table with its total and two signature fields. The result matches the schema of the form language.
