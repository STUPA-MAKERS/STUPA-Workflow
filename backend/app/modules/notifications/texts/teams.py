"""Builtin texts of the message of a Team to its members (``team_message``).

The mail catalogue reads them for the template editor. The sender is in
`team_pages.notify` and uses the same objects as its fallback. The mail is in no
notification kind, so a member cannot switch it off (spec 001853).
"""

from __future__ import annotations

TEAM_MESSAGE_KEY = "team_message"

TEAM_MESSAGE_SUBJECT: dict[str, str] = {
    "de": "{{ teamName }}: {{ subject }}",
    "en": "{{ teamName }}: {{ subject }}",
}
TEAM_MESSAGE_BODY: dict[str, str] = {
    "de": "Hallo,\n\n{{ senderName }} schreibt an die Mitglieder des Teams "
    "{{ teamName }}:\n\n{{ message }}\n",
    "en": "Hello,\n\n{{ senderName }} writes to the members of the team "
    "{{ teamName }}:\n\n{{ message }}\n",
}
TEAM_MESSAGE_PLACEHOLDERS: dict[str, str] = {
    "link": "Link zum Team (ohne den Platzhalter hängt die Mail ihn an)",
    "teamName": "Name des Teams",
    "senderName": "Name der Person, die die Nachricht schickt",
    "subject": "Betreff der Nachricht",
    "message": "Text der Nachricht",
}
