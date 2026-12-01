---
id: "000245"
title: Applicant transitions need actorIsApplicant
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-16
implementation:
  - backend/app/modules/flow/router.py
  - backend/app/shared/guards.py
scope:
  - backend/app/modules/flow
  - backend/app/shared/guards.py
  - backend/app/shared/config_schemas.py
---

# Applicant transitions need actorIsApplicant

The applicant must be able to fire only a manual transition that `actorIsApplicant` opens. Only the magic-link applicant, the applicant with an e-mail login session (spec 000583) and the logged-in creator must be able to use the applicant routes.
Any other person must get 403.
