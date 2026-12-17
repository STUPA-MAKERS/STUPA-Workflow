---
id: "000645"
title: A model is in the module of its subject
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/unit/test_models_metadata.py:test_model_in_module_of_its_subject"
implementation:
  - backend/app/modules/teams/models.py
  - backend/app/modules/application_types/models.py
  - backend/app/modules/webhooks/models.py
  - backend/app/modules/site_config/models.py
  - backend/app/modules/site_config/reads.py
scope:
  - backend/app/modules
---

# A model is in the module of its subject

A database model must be in the module that owns its subject. The models `Team`, `TeamMeetingSettings`, `TeamInfo`, `Role`, `RolePermission`, `Membership`, `MembershipRepresents` and `OidcMapping` must be in `teams`. The model `ApplicationType` must be in `application_types`. The models `Webhook` and `WebhookDelivery` must be in `webhooks`. The models `SiteConfigVersion`, `CdVariant` and `CdVariantLogo` must be in `site_config`, together with the branding schema and the read of the active site configuration. The module `admin` must hold no model. It keeps the admin routes and the services that write the site configuration and the design variants.

Reason: A module that needs a team or the branding then imports `teams` or `site_config` and not the whole administration, which imports almost every other module.

Test: A unit test reads the module of each of these models.
