---
id: "001621"
title: The timeline and the audit show the old and the new approval
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation:
  - backend/app/modules/applications/amend_mail.py
  - backend/app/modules/applications/service/reads.py
  - frontend/src/app/shared/decision/timeline-lines.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
---

# The timeline and the audit show the old and the new approval

A change of the approval (spec 001620) must add a timeline entry `Bewilligung geändert` (`Approval changed`) with the old and the new amount, the old and the new conditions, the reason, and the date and the Gremium of the decision. It must write an `application_decision` audit entry with the old and the new amount and the old and the new conditions. The applicant must get a mail with the old and the new amount and the old and the new conditions.

Reason: The change of an approval changes the money and the duties of the applicant and the money of the budget, so every reader must see it.

Test: A backend unit test checks the timeline entry, the audit entry and the mail for a change of the amount and for a change of only the conditions.
