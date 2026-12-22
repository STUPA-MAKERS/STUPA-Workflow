# workflow MCP server (antragsplattform-mcp)

An [MCP](https://modelcontextprotocol.io) server that lets agents act on the
antragsplattform through its HTTP API. Authentication uses a standard OAuth2
Authorization-Code + PKCE **browser grant**. On the first tool call the server opens the
platform login in your browser. It captures the result on a loopback redirect and
exchanges it for a scoped bearer token. The server caches the token locally and refreshes
it automatically.

The agent acts **as the logged-in user**. The platform still authorizes every action with
the RBAC permissions of that user, intersected with the granted OAuth scope.

## Setup

This server needs Python ≥ 3.11. Install it (editable) from this directory:

```bash
pip install -e .
```

Configure it in your MCP client. Set the platform URL with `ANTRAGSPLATTFORM_URL`:

```json
{
  "mcpServers": {
    "workflow": {
      "command": "antragsplattform-mcp",
      "env": {
        "ANTRAGSPLATTFORM_URL": "https://antrag.example.org",
        "ANTRAGSPLATTFORM_SCOPE": "read applications:write votes:write"
      }
    }
  }
}
```

- `ANTRAGSPLATTFORM_URL` (required) — the platform base URL.
- `ANTRAGSPLATTFORM_SCOPE` (optional) — space-separated OAuth scopes. The default is the
  full curated set (`read applications:write votes:write budget:write meetings:write
  todos:write teams:write paperless:use forms:write flows:write
  admin:write`). Narrow it to limit what the agent can do.
  The scope `paperless:use` (links with Paperless documents) is an opt-in scope: the
  consent page offers it only to a person with the permission `org.integration.paperless.use`, and it
  starts unticked, so tick it to give it to the agent.

The platform must have OIDC configured. It must also register the public client id of
this server (`antragsplattform-mcp`, set with `OAUTH_MCP_CLIENT_ID`). The platform accepts
loopback redirect URIs (`http://127.0.0.1:<port>/callback`) automatically for native
clients.

## Scopes → permissions

| Scope | Grants (capped by the user's own rights) |
|-------|------------------------------------------|
| `read` | read applications, budgets, votes, the meetings (`team.meeting.view`), the teams (`team.view`) and the team to-do boards (`team.board.view`, read only) where a role of yours gives the right (a role of the root team gives it in every team), audit, exports |
| `applications:write` | comment / transition / manage applications, capture an application on behalf of an applicant (`org.application.create_on_behalf`) |
| `votes:write` | create / open / close / cancel / manage votes through the team right `team.vote.run` (NEVER cast a ballot — only a human may do that. `team.vote.cast` is in `FORBIDDEN_PERMISSIONS` and is never grantable) |
| `budget:write` | book expenses, manage cost centers, invoices (`org.finance.invoice.manage`) & Bestellungen |
| `todos:write` | read and write the to-do boards through the team rights `team.board.edit` and `team.board.configure` (or the personal board); a role of the root team with `team.board.edit` writes the cards of every team board |
| `meetings:write` | the team rights `team.meeting.run` (meetings & agendas, and every vote of the team: the votes of its meetings and the application votes that no meeting holds), `team.protocol.edit` (minutes) and `team.protocol.finalize` (finalize & send the minutes) |

The meeting and vote rights are team rights. No global permission grants them. The
scope does not grant them either. It only
lets them through when your role in the meeting's team holds them (or you are admin).
A token without `meetings:write` cannot manage a meeting or write minutes, whatever your
team role says.

The meeting lead includes the votes of the meeting. A `meetings:write` token of a holder of
`team.meeting.run` can thus create, open, close and cancel the votes of that team's
meetings, the votes of its applications that no meeting holds, and change the current
agenda item, also without `votes:write`. `votes:write` lets `team.vote.run` through for all
other people who manage votes: the minute-taker and a team role with `team.vote.run`
only. A vote names the team UUID as `eligibleGroup`.

## Tools

Auth: `login`, `whoami`, `logout`.
Applications: `list_applications`, `get_application`, `get_application_timeline`,
`create_application`, `comment_application` (with optional `file_paths`).
Flow: `list_transitions`, `fire_transition`.
Votes: `get_vote`, `create_application_vote`, `open_vote`, `close_vote`, `cancel_vote`,
`create_meeting_vote` (also as a prepared draft), `open_meeting_vote`, `delete_meeting_vote`,
`vote_draw_lot` and `vote_next_round` (personnel
elections). There is no `cast_ballot` tool, because only
a human may cast a ballot.
Budget: `list_budgets`, `get_budget_applications`, `book_expense`, `list_expenses`.
Invoices: `list_invoices`, `get_invoice`, `create_invoice`, `update_invoice`,
`delete_invoice`, `parse_invoice` (ZUGFeRD/Factur-X PDF → fields + fileToken),
`upload_invoice_file`.
Attachments: `list_attachments`, `upload_attachment` (a local file, at most 10 MB, needs
`org.application.edit`), `download_attachment` (to a local file, after a clean virus scan),
`delete_attachment`. `download_attachment` also fetches the files of chat messages.
Chat files: `todo_comment` and `comment_application` take `file_paths`
(at most 5 local files per message). The tool uploads each one as a draft
(`POST /apply/attachments`) and binds the drafts to the new message.
Meetings: `list_meetings`, `get_meeting`, `create_meeting`, `update_meeting`, `delete_meeting`,
the agenda tools (`get_agenda` reads it), attendance (`get_attendance`, `set_attendance`, `reset_attendance`) and the
minute-taker handover (`protokollant_handover`, `cancel_protokollant_handover`).
Public meeting: `list_meeting_guests`, `admit_meeting_guest`, `admit_all_meeting_guests`,
`reject_meeting_guest`, `remove_meeting_guest`, `rename_meeting_guest`,
`get_meeting_join_link`, `rotate_meeting_join_code`. No tool casts a ballot for a guest.
On behalf: `create_application_on_behalf`, `search_on_behalf_applicants` (needs
`org.application.create_on_behalf`).
To-dos: `todo_boards`, `todo_board`, `todo_my_cards` (my cards on the other boards, by
board), `todo_all_boards` (every readable board with all its cards), `todo_card_get`, `todo_card_create`, `todo_card_update` (needs the card `version`),
`todo_card_move`, `todo_card_transfer` (to another board, optionally between two
neighbors), `todo_comment`, the checklist (subtasks)
`todo_checklist_add`, `todo_checklist_update`, `todo_checklist_remove`, the card parts
(`todo_card_assignee_*`, `todo_card_label_*`,
`todo_card_archive`, `todo_card_restore`) and the board setup (`todo_column_*`,
`todo_label_*`, `todo_board_update`).
Links between any two elements (spec 001409): `link_list`, `link_add`, `link_remove`,
`link_targets`, `link_view`.
Bestellungen of an Antrag (writes need `org.finance.order.manage`): `order_list`, `order_get`,
`order_create`, `order_update`, `order_set_status`, `order_delete`, `order_set_invoice`,
`invoice_orders`, `order_attachments`, `order_attachment_upload`, `order_attachment_delete`,
`order_list_all`, `order_applications`, `order_bookings`, `export_orders_xlsx`.
Veranstaltungen of the teams of the caller (a write needs the scope `todos:write`):
`event_list`, `event_get`, `event_teams`, `event_create`, `event_update`,
`event_set_status`, `event_delete`, `event_refs`, `event_series`, `event_series_create`,
`export_events_xlsx`. The money of an Event comes from its links (`link_add` with kind
`event`).
Personal, the own working time and absences (needs the opt-in scope `staff:use`):
`staff_me`, `staff_hints`, `staff_employment_get`, `staff_clock_in`, `staff_clock_out`,
`staff_entry_add`, `staff_entry_update`, `staff_entry_delete`, `staff_month_list`,
`staff_month_get`, `staff_month_close`, `staff_year_export`, `staff_kind_list`, `staff_absent_list`,
`staff_absence_list`, `staff_absence_preview`, `staff_absence_create`, `staff_absence_get`,
`staff_absence_withdraw`, `staff_absence_cancel`.
Teams and Kalender: `teams_overview`, `team_members`, `team_decisions`,
`team_attendance`, `get_team_info`, `set_team_info`, `get_team_info`, `set_team_info`, `notify_team_members`,
`calendar_entries`, `create_appointment`, `answer_appointment`.
Search and profile: `search`, `get_profile`.
Activity: `list_activity`, `get_activity_status`, `get_navigation_status`, `mark_activity_seen`.

Graph: `graph_read` (the elements of the caller and their relations, one page per call; needs `org.graph.view`).
Audit: `list_audit`, `verify_audit_chain` (live), `get_latest_audit_verification` (stored).

The list above is not complete. The server has about 400 tools in the modules of
`antragsplattform_mcp/tools/`, also for flow and form editing, protocols, delegations,
budget structure, downloads to a local file and the admin pages. Every API route that a
page of the app uses has a tool, except the closed exclusion list of spec (spec 001201);
`tests/test_route_parity.py` checks it. `.claude/skills/mcp/SKILL.md` maps each tool group to
its backend route.

## Token cache

Tokens live at `~/.config/antragsplattform-mcp/token-<hash>.json` (mode 600), one file per
platform URL. `logout` deletes the file. The next call runs the browser grant again.
