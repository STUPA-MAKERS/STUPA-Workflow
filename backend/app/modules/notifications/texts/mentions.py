"""Builtin texts of the mention mails.

The mail catalogue reads them for the template editor. The sender is
`applications.mention_mails` and uses the same objects as its fallback.
"""

from __future__ import annotations

from app.modules.notifications.texts.comments import (
    CHAT_BUBBLE_HTML,
)

#: The opt-out kind of the mention mail.
MENTION_KIND = "mention"
COMMENT_MENTIONED_KEY = "comment_mentioned"

COMMENT_MENTIONED_SUBJECT: dict[str, str] = {
    "de": "{{ actor }} hat Sie erwähnt: {{ applicationTitle }}",
    "en": "{{ actor }} mentioned you: {{ applicationTitle }}",
}
COMMENT_MENTIONED_BODY: dict[str, str] = {
    "de": "Hallo,\n\n{{ actor }} hat Sie in einem Kommentar zum Antrag "
    "„{{ applicationTitle }}“ erwähnt:\n\n{{ comment }}\n",
    "en": "Hello,\n\n{{ actor }} mentioned you in a comment on the application "
    '"{{ applicationTitle }}":\n\n{{ comment }}\n',
}
COMMENT_MENTIONED_HTML: dict[str, str] = {
    "de": '<p style="margin:0 0 1em;">Hallo,</p>'
    '<p style="margin:0;">{{ actor }} hat Sie in einem Kommentar zum Antrag '
    "„{{ applicationTitle }}“ erwähnt:</p>" + CHAT_BUBBLE_HTML,
    "en": '<p style="margin:0 0 1em;">Hello,</p>'
    '<p style="margin:0;">{{ actor }} mentioned you in a comment on the application '
    '"{{ applicationTitle }}":</p>' + CHAT_BUBBLE_HTML,
}
COMMENT_MENTIONED_PLACEHOLDERS: dict[str, str] = {
    "link": "Link zum Kommentar (ohne den Platzhalter hängt die Mail ihn an)",
    "actor": "Name der Person, die erwähnt hat",
    "applicationTitle": "Titel des Antrags",
    "applicationId": "ID des Antrags",
    "comment": "Kommentartext (Auszug; ohne Text die Namen der Dateien)",
    "commentAuthor": "Name der Kommentar-Autor:in",
    "commentAuthorInitials": "Initialen der Kommentar-Autor:in",
}
