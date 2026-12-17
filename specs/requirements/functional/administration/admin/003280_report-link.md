---
id: "003280"
title: Problem melden opens a configured address
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/unit/modules/admin/test_admin_extra_cov.py:test_put_help_page_writes_a_new_active_version"
  - "backend/tests/unit/modules/admin/test_admin_extra_cov.py:test_put_help_page_refuses_a_bad_report_address"
  - "backend/tests/unit/modules/admin/test_admin_router.py:test_help_page_read_and_save_need_admin_site"
  - "frontend/src/app/features/help/help-menu/help-menu.component.spec.ts:HelpMenuComponent"
  - "frontend/src/app/pages/admin/help/help.component.spec.ts:HelpComponent"
implementation: null
scope:
  - backend/app/modules/site_config
  - backend/app/modules/admin
  - frontend/src/app/features/help
  - frontend/src/app/pages/admin
---

# Problem melden opens a configured address

The page `Hilfe` of Verwaltung (`/admin/help`, permission `org.admin.site.manage`) must have the field `Adresse für Problem melden` (`help.reportUrl`) below `Adresse des Handbuchs`. The save must accept an empty value, an absolute `http` or `https` address and a `mailto:` address. It must answer 422 `help_report_url_invalid` for a different value.

While the field holds an address, the help menu must show `Problem melden` after `Handbuch im Wiki`, with and without a login, as a link to this address. An `http` or `https` address must open in a new tab. While the field is empty, the help menu must not show `Problem melden`. The code must have no default address.

The platform must have no report form, no report dialog and no record of a report.

Reason: A student body takes reports in a tool that it already uses, for example a form, an issue tracker or a mailbox. A link reaches this tool without a second system in the platform.

Test: A backend unit test saves an empty value, an `https` address and a `mailto:` address and expects 200, and saves `javascript:alert(1)` and expects 422. A frontend unit test of the help menu expects the link with an address, with and without a session, and no entry with an empty field.
