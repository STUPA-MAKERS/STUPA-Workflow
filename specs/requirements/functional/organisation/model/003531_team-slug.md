---
id: "003531"
title: Each team has a unique slug
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# Each team has a unique slug

Each team must have a slug that no other team has. A request with a slug in use must get 409 `team_slug_taken`. The migration must keep the slug of each Gremium. It must make the slug of each free team from its name and must give the root team the slug `organisation`. When a slug from the migration is in use, the migration must add the lowest free number as a suffix: `-2`, `-3`.

Reason: Public pages and addresses name a Gremium by its slug. A free team had only a name, so the migration must make a slug that cannot collide.

Test: A migration test makes two free teams with the same name and a Gremium with the slug `organisation`, runs the migration and reads four different slugs. A second team with a slug in use gets 409.
