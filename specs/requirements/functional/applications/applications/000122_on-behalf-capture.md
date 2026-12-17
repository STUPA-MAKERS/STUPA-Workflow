---
id: "000122"
title: An Antrag can be captured on behalf of a person
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/applications/service/on_behalf.py
  - backend/app/modules/applications/router.py
  - frontend/src/app/pages/applications/capture/application-capture.component.ts
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
---

# An Antrag can be captured on behalf of a person

A holder of `org.application.create_on_behalf` must be able to capture an Antrag for an existing account or for a guest with name and e-mail. The Antrag must belong to the applicant. The capture dialog must follow the pattern of "Buchung anlegen" (spec github.com/STUPA-MAKERS/ui-kit:000666).
