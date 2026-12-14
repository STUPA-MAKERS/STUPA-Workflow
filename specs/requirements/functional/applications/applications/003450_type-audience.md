---
id: "003450"
title: An Antragsart is public or open to chosen teams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
implementation:
  - backend/app/modules/application_types
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/forms
scope:
  - backend/app/modules/application_types
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/forms
---

# An Antragsart is public or open to chosen teams

Each Antragsart must have the switch "Öffentlich" and a list of teams. A team in the list is an inherent team of a Gremium or a free team (spec 003072). The audience of the Antragsart is:

- while "Öffentlich" is on: every person, also a visitor who is not signed in; the list of teams has no effect;
- while "Öffentlich" is off and the list holds at least one team: every signed-in person who is a member of one of these teams;
- while "Öffentlich" is off and the list is empty: every signed-in person.

An admin with `admin.types` must set the switch and the list in the tab "Formular" of the Antragsart (kit spec 003455). A new Antragsart and every Antragsart that exists before this change must have "Öffentlich" on and an empty list. When a team is deleted, it must leave every list; the switch stays as it is.

Reason: Some Antragsarten are only for the members of a Gremium or of a team, for example an internal request. Other people must not see or file them, and the public apply page must not offer them.

Test: A backend test reads and writes the switch and the list through the admin API and checks the defaults of a new type and the effect of a team delete.
