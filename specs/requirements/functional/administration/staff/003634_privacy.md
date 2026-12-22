---
id: "003634"
title: "The privacy export holds the staff data, and an erasure waits for the time limit"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - backend/app/
---

# The privacy export holds the staff data, and an erasure waits for the time limit

The privacy export of a person must hold the data of the feature of that person: the employment with its value sets and start values, the time entries, the absences with their kind and remark, the requests with their decisions, the months and the corrections. The export must hold no document of the feature and no list of such documents.

The erasure of a person must not delete the data of the feature before the time limit of (spec 003628) is over. The list of the erasure must name the employment and the last year that the platform still keeps. The erasure must not delete, change or name a document of the feature (spec 003358). After the erasure, the data must show the placeholder of an erased person in place of the name, and the worker must delete the data at the time limit.

Reason: The right of access covers the staff data. The employer must keep the records of the working time for the time limit, so an erasure cannot delete them earlier. A document is a stored record of its own with its own read rule (spec 003625), so the export and the erasure leave it alone.

Test: An integration test exports the data of an employee and finds the time entries and the absences, and no sheet and no list of documents. It erases the person, still finds the months, finds no document in the answer of the erasure, and after the worker run at the time limit finds no month.
