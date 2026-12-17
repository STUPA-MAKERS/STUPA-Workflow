"""Builtin texts of the mails of the feature Personal (spec 003622).

No text names the kind of an absence, a remark or a reason: a mailbox is not a safe
place for them. The sender is in `staff.mails` and uses the same objects as its fallback.
"""

from __future__ import annotations

STAFF_KIND = "staff"

REQUEST_MADE_KEY = "staff_request_made"
REQUEST_WITHDRAWN_KEY = "staff_request_withdrawn"
REQUEST_APPROVED_KEY = "staff_request_approved"
REQUEST_REJECTED_KEY = "staff_request_rejected"
ABSENCE_CHANGED_KEY = "staff_absence_changed"
MONTH_CLOSED_KEY = "staff_month_closed"
MONTH_RETURNED_KEY = "staff_month_returned"
MONTH_SIGNED_OFF_KEY = "staff_month_signed_off"
MONTH_CORRECTED_KEY = "staff_month_corrected"

SPAN_PLACEHOLDERS: dict[str, str] = {
    "link": "Link zur Seite (ohne den Platzhalter hängt die Mail ihn an)",
    "employee": "Name der beschäftigten Person",
    "firstDay": "Erster Tag der Abwesenheit",
    "lastDay": "Letzter Tag der Abwesenheit",
}
MONTH_PLACEHOLDERS: dict[str, str] = {
    "link": "Link zur Seite (ohne den Platzhalter hängt die Mail ihn an)",
    "employee": "Name der beschäftigten Person",
    "month": "Monat und Jahr",
}

_SPAN = "{{ firstDay }} bis {{ lastDay }}"
_SPAN_EN = "{{ firstDay }} to {{ lastDay }}"

#: Each mail: key -> (subject, body, placeholders).
STAFF_MAILS: dict[str, tuple[dict[str, str], dict[str, str], dict[str, str]]] = {
    REQUEST_MADE_KEY: (
        {
            "de": "Neuer Antrag auf Abwesenheit: {{ employee }}",
            "en": "New absence request: {{ employee }}",
        },
        {
            "de": f"Hallo,\n\nfür {{{{ employee }}}} gibt es einen Antrag auf Abwesenheit "
            f"vom {_SPAN}.\n",
            "en": f"Hello,\n\nthere is an absence request for {{{{ employee }}}} "
            f"from {_SPAN_EN}.\n",
        },
        SPAN_PLACEHOLDERS,
    ),
    REQUEST_WITHDRAWN_KEY: (
        {
            "de": "Antrag auf Abwesenheit zurückgezogen: {{ employee }}",
            "en": "Absence request withdrawn: {{ employee }}",
        },
        {
            "de": f"Hallo,\n\nder Antrag auf Abwesenheit für {{{{ employee }}}} vom {_SPAN} "
            "ist zurückgezogen.\n",
            "en": f"Hello,\n\nthe absence request for {{{{ employee }}}} from {_SPAN_EN} "
            "is withdrawn.\n",
        },
        SPAN_PLACEHOLDERS,
    ),
    REQUEST_APPROVED_KEY: (
        {
            "de": "Ihr Antrag auf Abwesenheit ist genehmigt",
            "en": "Your absence request is approved",
        },
        {
            "de": f"Hallo,\n\nIhr Antrag auf Abwesenheit vom {_SPAN} ist genehmigt.\n",
            "en": f"Hello,\n\nyour absence request from {_SPAN_EN} is approved.\n",
        },
        SPAN_PLACEHOLDERS,
    ),
    REQUEST_REJECTED_KEY: (
        {
            "de": "Ihr Antrag auf Abwesenheit ist abgelehnt",
            "en": "Your absence request is rejected",
        },
        {
            "de": f"Hallo,\n\nIhr Antrag auf Abwesenheit vom {_SPAN} ist abgelehnt. "
            "Den Grund finden Sie auf der Seite.\n",
            "en": f"Hello,\n\nyour absence request from {_SPAN_EN} is rejected. "
            "The page shows the reason.\n",
        },
        SPAN_PLACEHOLDERS,
    ),
    ABSENCE_CHANGED_KEY: (
        {
            "de": "Eine Abwesenheit von Ihnen wurde geändert",
            "en": "An absence of yours was changed",
        },
        {
            "de": f"Hallo,\n\neine Abwesenheit von Ihnen vom {_SPAN} wurde eingetragen, "
            "geändert oder storniert.\n",
            "en": f"Hello,\n\nan absence of yours from {_SPAN_EN} was entered, changed "
            "or cancelled.\n",
        },
        SPAN_PLACEHOLDERS,
    ),
    MONTH_CLOSED_KEY: (
        {
            "de": "Monat abgeschlossen: {{ employee }}, {{ month }}",
            "en": "Month closed: {{ employee }}, {{ month }}",
        },
        {
            "de": "Hallo,\n\n{{ employee }} hat den Monat {{ month }} abgeschlossen. "
            "Der Monat wartet auf die Abzeichnung.\n",
            "en": "Hello,\n\n{{ employee }} closed the month {{ month }}. "
            "The month waits for the sign-off.\n",
        },
        MONTH_PLACEHOLDERS,
    ),
    MONTH_RETURNED_KEY: (
        {
            "de": "Ihr Monat {{ month }} wurde zurückgegeben",
            "en": "Your month {{ month }} was returned",
        },
        {
            "de": "Hallo,\n\nIhr Monat {{ month }} wurde zurückgegeben. "
            "Den Grund finden Sie auf der Seite.\n",
            "en": "Hello,\n\nyour month {{ month }} was returned. The page shows the reason.\n",
        },
        MONTH_PLACEHOLDERS,
    ),
    MONTH_SIGNED_OFF_KEY: (
        {
            "de": "Ihr Monat {{ month }} ist abgezeichnet",
            "en": "Your month {{ month }} is signed off",
        },
        {
            "de": "Hallo,\n\nIhr Monat {{ month }} ist abgezeichnet.\n",
            "en": "Hello,\n\nyour month {{ month }} is signed off.\n",
        },
        MONTH_PLACEHOLDERS,
    ),
    MONTH_CORRECTED_KEY: (
        {
            "de": "Ihr Monat {{ month }} wurde korrigiert",
            "en": "Your month {{ month }} was corrected",
        },
        {
            "de": "Hallo,\n\nin Ihrem abgeschlossenen Monat {{ month }} wurde etwas "
            "korrigiert. Den Grund finden Sie auf der Seite.\n",
            "en": "Hello,\n\nyour closed month {{ month }} was corrected. "
            "The page shows the reason.\n",
        },
        MONTH_PLACEHOLDERS,
    ),
}
