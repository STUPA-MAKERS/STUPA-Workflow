"""Mail template catalogue: completeness and no drift.

The tests check three properties. Every catalogue entry carries DE and EN for the
subject and the body. The catalogue references the same builtin objects as the senders,
so the editor view and the real mail cannot drift apart. Every `template_key` that the
code really sends is part of the catalogue.
"""

from __future__ import annotations

from app.modules.notifications import service as svc
from app.modules.notifications.templates_catalogue import (
    CATALOGUE_BY_KEY,
    STATUS_UPDATE_TEAM_BODY,
    STATUS_UPDATE_TEAM_SUBJECT,
    TEMPLATE_CATALOGUE,
)
from app.modules.notifications.texts import comments, meetings, tasks


def test_every_spec_has_de_and_en() -> None:
    for spec in TEMPLATE_CATALOGUE:
        for lang in ("de", "en"):
            assert spec.subject_i18n.get(lang), f"{spec.key} subject {lang}"
            assert spec.body_i18n.get(lang), f"{spec.key} body {lang}"


def test_keys_unique() -> None:
    keys = [s.key for s in TEMPLATE_CATALOGUE]
    assert len(keys) == len(set(keys))


def test_builtins_are_shared_objects() -> None:
    assert CATALOGUE_BY_KEY["status_update"].subject_i18n is svc._BUILTIN_NOTIFY_SUBJECT
    assert CATALOGUE_BY_KEY["magic_link"].body_i18n is svc._BUILTIN_MAGIC_LINK_BODY
    assert CATALOGUE_BY_KEY["task_new"].subject_i18n is tasks.BUILTIN_TASK_SUBJECT
    assert CATALOGUE_BY_KEY["comment_team"].body_i18n is comments.BUILTIN_TEAM_BODY
    assert CATALOGUE_BY_KEY["meeting_created"].subject_i18n is meetings.BUILTIN_MEETING_SUBJECT
    assert (
        CATALOGUE_BY_KEY["delegation_revoked"].body_i18n is meetings.BUILTIN_DELEGATION_REVOKED_BODY
    )


def test_dead_role_templates_are_gone() -> None:
    """Leave the role mails out of the catalogue, because no code sends them."""
    assert "role_assigned" not in CATALOGUE_BY_KEY
    assert "role_revoked" not in CATALOGUE_BY_KEY


def test_status_update_team_mirrors_status_update() -> None:
    """Give ``status_update_team`` the kind and the placeholders of ``status_update``.

    It is the team-facing default of the notify action, backed by the single-source
    builtins.
    """
    team = CATALOGUE_BY_KEY["status_update_team"]
    base = CATALOGUE_BY_KEY["status_update"]
    assert team.kind == "status_update"
    assert set(team.placeholders) == set(base.placeholders)
    assert team.subject_i18n is STATUS_UPDATE_TEAM_SUBJECT
    assert team.body_i18n is STATUS_UPDATE_TEAM_BODY
    assert team.key == svc.TEAM_NOTIFY_TEMPLATE_KEY


def test_worker_reminder_uses_catalogue() -> None:
    import worker.task_reminders as tr

    assert tr._BUILTIN_REMINDER_SUBJECT is CATALOGUE_BY_KEY["task_reminder"].subject_i18n


def test_all_sent_keys_are_catalogued() -> None:
    """Keep every template_key that a sender really uses editable in the catalogue."""
    sent = {
        "status_update",
        "status_update_team",
        "task_new",
        "task_reminder",
        "comment_applicant",
        "comment_team",
        "approved_amount_changed",
        "meeting_created",
        "delegation_granted",
        "delegation_revoked",
        "magic_link",
    }
    assert sent <= set(CATALOGUE_BY_KEY)


def test_status_update_names_the_title() -> None:
    """The status mail names the title in subject and body (spec 003901).

    Without a title, neither the subject nor the body has quotation marks.
    """
    from app.modules.notifications.templating import render_mail

    expected = {
        ("de", "Beamer"): (
            "Aktualisierung zu Ihrem Antrag „Beamer“",
            "es gibt eine Aktualisierung zu Ihrem Antrag „Beamer“.",
        ),
        ("de", ""): (
            "Aktualisierung zu Ihrem Antrag",
            "es gibt eine Aktualisierung zu Ihrem Antrag.",
        ),
        ("en", "Beamer"): (
            'Update on your application "Beamer"',
            'there is an update on your application "Beamer".',
        ),
        ("en", ""): (
            "Update on your application",
            "there is an update on your application.",
        ),
    }
    for (lang, title), (subject, sentence) in expected.items():
        rendered = render_mail(
            subject_i18n=svc._BUILTIN_NOTIFY_SUBJECT,
            body_i18n=svc._BUILTIN_NOTIFY_BODY,
            context={"applicationTitle": title, "status": ""},
            lang=lang,
        )
        assert rendered.subject == subject
        assert sentence in rendered.text
