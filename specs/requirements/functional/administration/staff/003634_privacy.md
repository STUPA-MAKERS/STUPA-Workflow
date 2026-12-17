---
id: "003634"
title: "The privacy export holds the staff data, and an erasure waits for the time limit"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
---

# The privacy export holds the staff data, and an erasure waits for the time limit

The privacy export of a person must hold the data of the feature of that person: the employment with its value sets and start values, the time entries, the absences with their kind and remark, the requests with their decisions, the months, the corrections and the list of the documents.

The erasure of a person must not delete the data of the feature before the time limit of (spec 003628) is over. The list of the erasure must name the employment and the last year that the platform still keeps, and must name each document of the feature as in (spec 003358). After the erasure, the data must show the placeholder of an erased person in place of the name, and the worker must delete the data at the time limit. An erasure must replace the name of the person in the signature lines of no stored document.

Reason: The right of access covers the staff data. The employer must keep the records of the working time for the time limit, so an erasure cannot delete them earlier.

Test: An integration test exports the data of an employee and finds the time entries and the absences. It erases the person, still finds the months, and after the worker run at the time limit finds none.
