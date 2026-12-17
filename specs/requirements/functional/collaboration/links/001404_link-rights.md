---
id: "001404"
title: A person links what the person reads and writes on one end
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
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
| meeting, TOP | `team.meeting.run` in the team of the meeting |
| vote | `team.vote.run` or `team.meeting.run` in the team of the vote |
| Termin | the creator, or `org.calendar.manage` |
| team | `org.admin.team.manage` |
| invoice | `org.finance.invoice.manage` (spec 003582) |
| Buchung | `org.finance.booking.manage` |
| Bestellung | `org.finance.order.manage` (spec 002887) |
| Veranstaltung | a member of the team of the Veranstaltung |
| cost centre | `org.finance.budget.configure` |
| card | `team.board.edit` on the board of the card |
| Paperless document | none: the other end must give the change right, and a link with this end needs `org.integration.paperless.use` |
| web address | none: the other end must give the change right (spec 003396) |

Reason: A link changes how others see an element, so it needs a change right. One end is enough, so that the person who works on an invoice can link it to an Antrag that the person only reads.

Test: A backend unit test per kind refuses a person with read rights only on both ends and accepts a person with the change right on one end.
