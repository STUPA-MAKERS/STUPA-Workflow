---
id: "002762"
title: Paperless has a feature switch
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-09
tests:
  - "backend/tests/integration/modules/features/test_features_api.py:test_a_feature_that_is_off_answers_feature_disabled_to_the_admin"
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_while_the_feature_is_off_the_worker_calls_nothing"
  - "backend/tests/unit/modules/site_config/test_features.py:test_every_route_of_the_app_is_in_the_expected_feature"
  - "frontend/src/app/core/api/paperless.service.spec.ts:PaperlessService"
implementation:
  - backend/app/modules/site_config/features.py
  - backend/app/feature_routes.py
  - backend/worker/paperless.py
  - frontend/src/app/core/features/feature.service.ts
  - frontend/src/app/core/api/paperless.service.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# Paperless has a feature switch

Paperless must have a switch under /admin/features (`paperless`). The switch must be on until an admin switches it off, as each feature is. While it is off, the platform must not call Paperless: the routes under `/api/paperless` and `/api/admin/paperless` and the copy route of the insert must answer 404 `feature_disabled`, and the platform must show no element of the integration (the admin page `Paperless`, the slash command `Paperless` and the link kind of (spec 002763)).

The links with a Paperless end must be on while the switch is on and the connection has an address and a token. In each other case, `Verknüpfen` must not offer the kind, and `Verknüpft` and the graph must not show a link with a Paperless end. The stored connection, the switch of the insert (spec 002512) and the stored links must stay. When the switch goes on again, the stored links must show again, and the insert must return to the state of its switch.

Reason: An admin stops the whole integration with one press, for example during a move of the archive, and loses no setting. The links need no second switch, because the admin chooses them with the connection.

Test: An integration test switches `paperless` off, gets `feature_disabled` from the admin route and reads no Paperless link. It switches the feature on and reads the link and the stored switch of the insert again. A second test removes the token of the connection and reads no Paperless link.
