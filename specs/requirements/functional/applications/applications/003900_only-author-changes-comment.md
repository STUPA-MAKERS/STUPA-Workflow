---
id: "003900"
title: Only the author edits or deletes a comment
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/applications/service/comments.py
  - backend/app/modules/applications/router.py
  - frontend/src/app/pages/applications/applications-detail.component.ts
  - frontend/src/app/pages/orders/order-comments.directive.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
  - frontend/src/app/pages/orders
---

# Only the author edits or deletes a comment

Only the author of a comment of an Antrag may edit or delete it.
No permission lets a person edit or delete the comment of another person, also not `application.manage`.
The API must answer 403 to the edit and to the delete of a comment of another person.
The comments of an Antrag must show the buttons to edit and to delete only on the own comments, also in the detail of a Bestellung.

Reason: A holder of `application.manage` could change and remove the comments of applicants and of other members (Frederik, 2026-12-17).

Test: A backend unit test edits a comment of another person with `application.manage` and gets 403. Frontend unit tests show the buttons only on the own comment, also for a holder of `application.manage`.
