---
id: "003283"
title: The platform has no tickets
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
replaces:
  - "000314"
tests:
  - "backend/tests/integration/test_migrations.py:test_drop_tickets"
  - "backend/tests/unit/test_no_tickets.py:test_no_ticket_route_exists"
implementation: null
scope:
  - backend/app
  - backend/migrations
  - backend/worker
  - frontend/src/app
  - mcp/
---

# The platform has no tickets

The platform must have no tickets: no ticket module, no route under `/api/tickets` or `/api/admin/ticket-areas`, no page `/tickets`, no ticket mailbox, no ticket mail, no MCP tool of a ticket and no ticket part in the search, the activity page, the graph, the links, the navigation marks, the privacy export and the account merge.

One migration must drop the ticket tables and must delete the data that belongs to the tickets:

- the attachments of the tickets and of their notes, and their files in the object store,
- the links of the kind `ticket` and the Paperless filings of the kind `ticket_file`,
- the events `ticket.created`, `ticket.message` and `ticket.status` in the subscriptions of the webhooks,
- the overrides of the ticket mail templates and the mail and push preferences of the ticket kinds,
- the permissions `ticket.manage`, `ticket.work` and `admin.ticket_mail` in the roles and in the Gremium roles,
- the keys `tickets` of the site configuration and the feature switch `tickets`.

The deploy setting `TICKET_MAIL_HOST_ALLOWLIST` must go away.

Reason: The student body takes reports through a link (spec 003280). Ticket data that stays without a page cannot be read, corrected or erased by a person.

Test: A migration test fills each ticket table and each list above, runs the upgrade and finds no ticket row and no ticket key. A backend test calls `GET /api/tickets` and expects 404.
