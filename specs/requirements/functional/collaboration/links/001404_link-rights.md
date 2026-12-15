---
id: "001404"
title: A person links what the person reads and writes on one end
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation:
  - backend/app/modules/todos/link_rights.py
scope:
  - backend/app/modules/todos
---

# A person links what the person reads and writes on one end

A person must be able to add or remove a link only when the person reads both elements and may change at least one of them. The change right of each kind must be:

| Kind | Change right |
| --- | --- |
| Antrag | the edit right of the Antrag |
| meeting, TOP | `session.manage` in the team of the meeting |
| vote | `vote.manage` or `session.manage` in the team of the vote |
| Termin | the creator, or `calendar.manage` |
| team | `admin.teams`, or `team.manage` in the team |
| invoice | `invoice.manage` (spec 003582) |
| Buchung | `budget.book` |
| Bestellung | `order.manage` (spec 002887) |
| Veranstaltung | a member of the team of the Veranstaltung |
| cost centre | `budget.structure` |
| card | `todo.write` on the board of the card |
| Paperless document | none: the other end must give the change right, and a link with this end needs `paperless.use` |
| web address | none: the other end must give the change right (spec 003396) |

Reason: A link changes how others see an element, so it needs a change right. One end is enough, so that the person who works on an invoice can link it to an Antrag that the person only reads.

Test: A backend unit test per kind refuses a person with read rights only on both ends and accepts a person with the change right on one end.
