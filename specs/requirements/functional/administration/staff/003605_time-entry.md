---
id: "003605"
title: "A day has time entries"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A day has time entries

An employee must be able to add, change and delete time entries for each day of the employment. A time entry must have a begin, an end, the minutes of the break and an optional remark of at most 500 characters. A day may have several time entries. The end must be after the begin and at most 24 hours later. An entry that ends after midnight must count for the day of its begin. The time zone of the platform must decide the day.

Reason: The old Excel file has begin, end and break per day. Split days need more than one entry.

Test: A backend unit test adds two entries for one day and an entry from 22:00 to 02:00 and finds its hours on the day of its begin. An end before the begin gets 422.
