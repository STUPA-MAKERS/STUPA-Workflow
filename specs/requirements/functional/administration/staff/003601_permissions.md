---
id: "003601"
title: "Three permissions and the employment open the feature"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# Three permissions and the employment open the feature

The permission catalogue must have these four keys with the scope `organisation` (spec 003537):

| Key | Gives |
| --- | --- |
| `org.staff.absence.view` | The read of the approved absences of the other employees in the Kalender (spec 003626) |
| `org.staff.approve` | The decision on requests (spec 003612), the sign-off and the return of months (spec 003620) and the reads of (spec 003602) |
| `org.staff.manage` | The employments, and each time entry, absence, month and balance of each employee (spec 003602) |
| `org.admin.staff.manage` | The settings of the feature (spec 003636) |

A person with `org.admin.role.manage` gives the keys to roles of the root team (spec 003538). The role `admin` of the root team must not hold `org.staff.absence.view`, `org.staff.approve` or `org.staff.manage` unless a person gives it to that role. This is an exception to (spec 003539). The role `admin` holds `org.admin.staff.manage` as each other key of the area `admin`.

No permission must give the own data. A person with an employment (spec 003604) must be able to use the feature for the own time entries, absences, requests, months and balances, from the start of the employment and for each later time. No key must include one of the other keys: `org.staff.manage` must not give a decision or a sign-off, and `org.staff.approve` must not give a change of data. The platform must find the holders of a key only with the holder query (spec 003706). No code must name a role key for the feature.

A person without an employment and without one of the keys `org.staff.absence.view`, `org.staff.approve` and `org.staff.manage` must see no part of the feature outside the settings page. Each route of the feature must answer 404 to such a person, as for an element that does not exist.

Reason: Who approves and who manages the staff differs per organisation, so the catalogue holds a key for each. The employment already says who is an employee, so a second grant for the own data would only be a second place to forget. An admin sets up the platform but must not read the working time of each employee by default.

Test: A backend unit test calls each route of the feature as a person without an employment and without a key and gets 404. A person with only the role `admin` gets 404 from the list of the employments and 200 from the settings. A holder of only `org.staff.manage` gets 403 for a decision on a request. A unit test finds the four keys in the catalogue with the scope `organisation`.
