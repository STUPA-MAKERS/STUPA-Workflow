---
id: "003347"
title: A reader with a limited view gets an Antrag PDF without the hidden answers
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/documents
---

# A reader with a limited view gets an Antrag PDF without the hidden answers

If the detail page does not show each field of the Antrag to a person (spec 000882), "Als PDF öffnen" (spec 000880) must build the content of (spec 003346) from the view of that person. An answer that the person must not see must have the text `(nicht sichtbar)` as its value. The dataset must not hold the hidden answer. The platform must not store this PDF (spec 003337).

Reason: The PDF must not show more than the page shows. The dataset is an attached file of the PDF (rule 000027 of STUPA-MAKERS/templates), so the hidden answer must not be in the dataset at all.

Test: An integration test opens the PDF as an observer. The dataset that the stub gets holds `(nicht sichtbar)` and not the text of the PII answer or the e-mail of the applicant. No document and no version is new.
