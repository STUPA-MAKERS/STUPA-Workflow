---
id: "003603"
title: "Nobody decides on the own data"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Nobody decides on the own data

A person must not decide on the own request, must not sign off or return the own month and must not correct the own signed-off month (spec 003621), also with `org.staff.approve` or `org.staff.manage`. Such an action must answer 403 `own_staff_decision`. The page must not show the action for the own data.

When no other active person holds `org.staff.approve`, an open request and a closed month must stay as they are. The page must then show the request or the month to the employee and to each holder of `org.staff.manage` with a mark, as in (spec 003609), with an optional text from the settings. No person and no job must decide in place of the missing holder.

Reason: Four eyes: an approver who is also an employee must not approve the own vacation. A fallback approver would be a hidden second rule for who decides, so the organisation must give the permission to a second person.

Test: A backend unit test lets an employee with `org.staff.approve` approve the own request and gets 403. With no other holder, the read of the request has the mark for a missing approver and the request stays open.
