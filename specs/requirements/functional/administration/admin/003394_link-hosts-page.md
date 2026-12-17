---
id: "003394"
title: The admin page Link-Hosts holds the allowed hosts of web links
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation:
  - backend/app/modules/admin/router/site_router.py
  - backend/app/modules/admin/site_config_service.py
  - backend/app/shared/permissions.py
  - frontend/src/app/pages/admin/link-hosts/link-hosts.component.ts
  - frontend/src/app/pages/admin/admin-list/admin-pages.ts
scope:
  - backend/app/modules/admin
  - frontend/src/app/pages/admin
---

# The admin page Link-Hosts holds the allowed hosts of web links

The admin area must have the page `Link-Hosts` at `/admin/link-hosts` in the group `Erscheinungsbild` of the admin navigation, after `Funktionen`. Only a person with the permission `org.admin.integration.manage` (spec 003581) must be able to open the page and to change the list.

The page must show the list of the entries of (spec 003392), with an action to add an entry and an action to remove an entry. The save of an entry that is not a host name, or a host name after `*.`, must answer 422 `link_host_invalid`. An entry with a scheme, a path, a port or an IP address is not a host name. The list must not hold the same entry twice.

The save must write a new version of the site configuration and an audit entry. A revert of that entry must set the list back. After the update, the list must be empty. While the list is empty, the kind `Web-Link` must not show in `Verknüpfen` (spec 003395).

Reason: The admin decides which pages a link may lead to. The page is one of the pages of `org.admin.integration.manage` (spec 003581). An empty list is the off state, so the platform needs no feature switch for web links.

Test: A backend integration test saves a list without and with `org.admin.integration.manage`, refuses `https://example.org` and `10.0.0.1` with `link_host_invalid`, and reverts the audit entry. A frontend unit test adds and removes an entry.
