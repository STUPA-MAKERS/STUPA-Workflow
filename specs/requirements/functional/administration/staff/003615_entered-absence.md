---
id: "003615"
title: "An absence of a kind without a decision is entered and has no cause"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# An absence of a kind without a decision is entered and has no cause

Only a holder of `org.staff.manage` must be able to enter, change and delete an absence of a kind that needs no decision. Such an absence must have only the fields of (spec 003611) and a mark that says that a certificate exists. The feature must have no field and no file for a diagnosis or a cause. The remark of such an absence must show only to a holder of `org.staff.manage`.

When an absence with the effect `ist_equals_soll` and the mark for a certificate covers a day of an approved absence with the effect `vacation`, the two may overlap, the vacation day must go back to the remaining vacation, and the history of the vacation absence must show it. When the mark goes away, the day must count as vacation again.

Reason: A sickness is health data, so the platform stores only that the person is absent and that a certificate exists. German law (§ 9 BUrlG) gives back the vacation days of a sickness with a certificate.

Test: A backend unit test enters an absence with the mark for a certificate over 2 days of an approved vacation and finds 2 days back. An employee who enters such an absence gets 403. The API has no field for a diagnosis or a file.
