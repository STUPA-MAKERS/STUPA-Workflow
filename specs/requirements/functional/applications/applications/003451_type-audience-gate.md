---
id: "003451"
title: Only the audience of an Antragsart sees it and files it
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/application_types
  - backend/app/modules/applications
  - frontend/src/app/features/apply
scope:
  - backend/app/modules/application_types
  - backend/app/modules/applications
  - frontend/src/app/features/apply
---

# Only the audience of an Antragsart sees it and files it

`GET /api/application-types` must list only the Antragsarten whose audience (spec 003450) holds the caller. A person with `org.admin.form.manage`, `org.application.view` or `org.application.create_on_behalf` must get every Antragsart, as before; each entry must then say in the field `usable` whether the audience holds the caller. Step "Antragsart wählen" of the apply wizard must offer only the entries with `usable` true. The read of the form of an Antragsart for the apply wizard and the create of an Antrag (`POST /api/applications`) must answer 404 for an Antragsart whose audience does not hold the caller, the same as for an unknown Antragsart. A type change of an Antrag (spec 001661) to such an Antragsart must also answer 404.

The gate must not apply:

- to the admin pages of the Antragsarten (`org.admin.form.manage`);
- to the capture on behalf of an applicant (`org.application.create_on_behalf`, spec 000122): the capture offers and accepts every Antragsart that accepts an Antrag;
- to an Antrag that exists: its reads and its edits keep their rules when the audience of its Antragsart changes, and it shows the name of its Antragsart from its own read (spec 003456).

Membership in a team is the membership of (spec 003519).

Reason: The audience is a gate of the server. A hidden entry in the list alone does not stop a direct call.

Test: Backend tests list the types as a visitor, as a team member and as another signed-in person, and check the 404 of the form read, the create and the type change, that a holder of `org.application.view` gets every type with `usable`, and that the capture on behalf accepts a restricted type.
