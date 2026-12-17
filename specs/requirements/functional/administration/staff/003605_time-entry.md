---
id: "003605"
title: "A day has time entries"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A day has time entries

An employee must be able to add, change and delete the own time entries for each day of the employment in an open month (spec 003619). A time entry must have a begin, an end, the minutes of the break and an optional remark of at most 500 characters. A day may have several time entries. Two entries of one employee must not overlap (422). The end must be after the begin and at most 24 hours later. The break must be shorter than the entry. An entry that ends after midnight must count for the day of its begin. The setting `local_timezone` of the platform must decide the day and the time of the day (spec 003557).

Reason: Split days need more than one entry. The day of the server in UTC is not the day of the employee.

Test: A backend unit test adds two entries for one day and an entry from 22:00 to 02:00 and finds its hours on the day of its begin. An end before the begin gets 422. An entry that overlaps a second entry gets 422.
