---
id: "003595"
title: The OAuth scope of the team rights has the name teams:write
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/modules/auth
  - frontend/src/app/pages/account
  - mcp/
---

# The OAuth scope of the team rights has the name teams:write

The OAuth scope that lets a token change a team (spec 003590) must have the name `teams:write`. The scope `committees:write` must not exist. A request that asks for `committees:write` must get the error `invalid_scope`.

The migration must replace `committees:write` with `teams:write` in the column `scope` of each row of `oauth_token` and of `oauth_authorization_code`. It must change no other scope of the row. It must not change a token hash, an expiry or a revoke.

The MCP server must ask for `teams:write` in its default scope. The migration must move each override of the old UI texts of the scope in `ui_translation` to the new keys. The UI texts of the scope must be these:

| UI text | German | English |
| --- | --- | --- |
| `account.scope.teams_write.label` | Teams bearbeiten | Edit teams |
| `account.scope.teams_write.desc` | Info eines Teams ändern, Mitglieder benachrichtigen. | Change the Info of a team, notify its members. |

Reason: The scope carries rights on teams, and the platform has no Gremium as a separate element. A stored grant with a name that the server does not know gives no right. The migration keeps each grant of each person.

Test: A migration test stores a token with the scope `read committees:write` and runs the migration. The token has the scope `read teams:write`, the same hashes and the same expiry. A unit test finds `teams:write` and no `committees:write` in the scope list of the server and in the default scope of the MCP server. An authorize request with `committees:write` gets `invalid_scope`.
