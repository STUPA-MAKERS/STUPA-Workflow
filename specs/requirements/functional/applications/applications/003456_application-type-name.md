---
id: "003456"
title: An Antrag carries the name of its Antragsart
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
implementation:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
  - frontend/src/app/pages/tasks
  - frontend/src/app/features/apply
scope:
  - backend/app/modules/applications
  - frontend/src/app/pages/applications
  - frontend/src/app/pages/tasks
  - frontend/src/app/features/apply
---

# An Antrag carries the name of its Antragsart

Every read of an Antrag must hold the name of its Antragsart in every language, as a map from the language to the name, in the field `typeName`: the Anträge list, the detail of an Antrag, the reads of the applicant ("Meine Anträge" and the status page) and the Aufgaben. A change of the Antragsart in the history must hold the names of the old and the new Antragsart. The pages must show the name of these fields in the language of the interface and must not look it up in the list of the Antragsarten (`GET /api/application-types`).

Reason: The list of the Antragsarten holds only the types that the person may file (spec 003451). A person who reads an Antrag of another type, for example as a member of a Gremium, must still see the name of its type.

Test: Backend tests read `typeName` in each of these reads, also for a person outside the audience of the type. The unit tests of the pages show the name from the read while the list of the Antragsarten is empty.
