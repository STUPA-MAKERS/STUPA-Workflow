---
id: "003429"
title: Each search for a record in a form uses the lookup field of the kit
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
implementation: null
scope:
  - frontend/src/app
---

# Each search for a record in a form uses the lookup field of the kit

A field of a form in which a person searches a record on the server and chooses one must be the `lookup` field or `app-lookup` of the kit (spec github.com/STUPA-MAKERS/ui-kit:003421). The app must give only the search and the texts. These fields must change to `app-lookup`:

| Field | Place |
| --- | --- |
| Vorgänger of an Antrag | `features/apply/predecessor-field` |
| Antrag of a Buchung | `pages/expenses/booking-form` |
| Account of an Antrag captured for an applicant | `pages/applications/capture` |

A dialog that searches and lists records, for example `app-search-window`, is not a field and stays as it is.

Reason: Each of these fields has its own code for the query, the delay, the choice and the clear button. One kit field gives them the same behaviour and removes this code from the app.

Test: A frontend unit test of each of the three fields finds an `app-lookup` and no `app-autocomplete`. A lint test finds no `app-autocomplete` in the app.
