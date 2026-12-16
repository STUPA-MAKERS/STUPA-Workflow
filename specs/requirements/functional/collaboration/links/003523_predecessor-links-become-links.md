---
id: "003523"
title: Each stored Vorgänger becomes a link
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation:
  - backend/migrations/versions
scope:
  - backend/migrations
  - backend/app/modules/applications
  - backend/app/modules/todos
---

# Each stored Vorgänger becomes a link

The migration that removes the tables `application_link` and `application_link_event` must first copy each row of `application_link` to a row of `link` between the two Anträge (spec 001401). The time of the link must be the time when the Vorgänger was set. The creator of the link must be the person who set the Vorgänger. When that person does not exist, the creator must be the person who created the Folgeantrag. When neither person exists, the row must not be copied. When the two Anträge already have a link, the row must not be copied. The rows of `application_link_event` must not be copied. The entries of the audit log must stay.

Reason: The owner removed the Vorgänger feature on 2026-12-16 and chose that the Anträge that belong together stay connected. A link of `Verknüpft` keeps this without the rules of a Vorgänger. The audit log is append-only.

Test: A migration test fills `application_link` with a pair, a pair that already has a link and a pair without a known person, runs the upgrade and finds one new row of `link`, with the time and the creator of the pair.
