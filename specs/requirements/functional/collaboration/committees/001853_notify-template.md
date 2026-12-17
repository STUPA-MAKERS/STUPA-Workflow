---
id: "001853"
title: The members message is a mail template
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "backend/tests/integration/modules/team_pages/test_team_notify.py:test_manager_notifies_every_active_member"
implementation:
  - backend/app/modules/notifications/texts/teams.py
  - backend/app/modules/notifications/templates_catalogue.py
scope:
  - backend/app/modules/team_pages
  - backend/app/modules/notifications
---

# The members message is a mail template

The message must use the mail template `team_message`, which an admin edits on the page of the mail templates (DE and EN). The placeholders must be `teamName`, `senderName`, `subject` and `message`. The mail must link the team page `/teams/{id}`. A member must not be able to switch the mail off in the own notification settings.

Reason: The text of the frame follows the branding like every other mail. A message of the team is official, like the mails of an Umlaufverfahren.

Test: A backend test that the catalogue holds `team_message` and that a send ignores the notification preferences.
