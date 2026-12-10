---
id: "003368"
title: Each document type of the platform has a UUID that does not change
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
---

# Each document type of the platform has a UUID that does not change

A document type is one configured kind of paper of the platform. The platform must have one document type for each document form (spec 003338), one for each Antragsart (spec 003311), one for the protocol (spec 003348) and one for the Haushaltsplan (spec 003354). Each document type must have a UUID, the Type UUID. The platform must make this UUID at random when it makes the type. The Type UUID must not change when an admin changes the ID, the edition, the title or a different value of the type. No route must set or change it. The platform must make the type of an Antragsart with the Antragsart. The types of the protocol and of the Haushaltsplan must exist in each installation. Such a type must exist also while an admin has set no assignment for it.

Reason: The ID of a type is a text that an admin can change, and two types can have the same ID at different times. The UUID names one configuration of one installation, so the symbol holds it (spec 003328). A type that exists before its assignment gives each PDF of an element a type to name.

Test: A backend unit test makes a document form and an Antragsart and reads a Type UUID for each. It changes the ID of the form and reads the same UUID. A migration test finds one type for each Antragsart, one for the protocol and one for the Haushaltsplan. A PATCH that names the UUID gets 422.
