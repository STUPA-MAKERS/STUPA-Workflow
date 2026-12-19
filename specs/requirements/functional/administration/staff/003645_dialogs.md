---
id: "003645"
title: "Each form of the page opens as a dialog"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# Each form of the page opens as a dialog

Each form of the page must open as a dialog of the ui-kit over the calendar, and must not be a page or a sheet of its own:

| Dialog | Fields |
| --- | --- |
| Time entry | The day, the begin, the end, the break and the remark (spec 003605); for a closed or signed-off month the reason (spec 003621) |
| Absence | The kind, the first and the last day with their half days and the remark (spec 003611); before the send the preview of (spec 003612) with the mark of (spec 003614); for an entered absence the mark for a certificate (spec 003615) |
| Reject a request | The reason (spec 003612) |
| Return a month | The reason (spec 003620) |

The actions "Zeit eintragen" and "Abwesenheit beantragen" must be in the head of the page on each level, for a person who can use them. A new time entry must start with the chosen day. A form dialog must have the normal padding of a dialog. A failed save must keep the dialog open with the error at its field.

Reason: A dialog keeps the calendar in view behind the form, so the person keeps the place.

Test: A frontend unit test presses "Zeit eintragen" on a chosen day and finds a dialog with that day. A reject without a reason keeps the dialog open with an error.
