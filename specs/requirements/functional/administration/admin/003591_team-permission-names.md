---
id: "003591"
title: Every team permission has a German and an English name
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/shared
  - frontend/src/app/core/i18n
  - frontend/src/app/pages/admin/roles
---

# Every team permission has a German and an English name

Each key of the scope `team` of the permission catalogue (spec 003537) must have a name in German and in English. The names must be the UI texts `admin.perm.<key>` of the built-in catalogue, like the names of the other keys (spec 003017). The UI texts `admin.gremiumPerm.<key>` must not exist. The names are:

| Key | German | English |
|---|---|---|
| `team.view` | Team lesen | Read the team |
| `team.role.manage` | Rollen des Teams verwalten | Manage the roles of the team |
| `team.info.edit` | Info bearbeiten | Edit info |
| `team.member.notify` | Mitglieder benachrichtigen | Notify members |
| `team.meeting.view` | Sitzungen lesen | Read meetings |
| `team.meeting.edit` | Sitzungen vorbereiten | Prepare meetings |
| `team.meeting.run` | Sitzungen leiten | Run meetings |
| `team.meeting.delete_final` | Abgeschlossene Sitzungen löschen | Delete finalized meetings |
| `team.vote.run` | Abstimmungen führen | Run votes |
| `team.vote.cast` | Abstimmen | Vote |
| `team.protocol.edit` | Protokoll führen | Write minutes |
| `team.protocol.finalize` | Protokoll finalisieren & senden | Finalize and send minutes |
| `team.board.view` | Board lesen | Read the board |
| `team.board.edit` | Karten bearbeiten | Edit cards |
| `team.board.configure` | Board einrichten | Set up the board |
| `team.vote.substitute` | Stellvertretung | Substitute |

Reason: The page of a role shows the name of a permission (spec 003018). The keys of the two old catalogues had two families of UI texts. One family follows the one catalogue.

Test: A backend unit test reads both catalogue files and fails for each key of the scope `team` without a non-empty `admin.perm.<key>` text.
