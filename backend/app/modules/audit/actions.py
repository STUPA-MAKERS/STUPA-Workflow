"""Audited actions.

This is the closed catalog of security-relevant and config-relevant operations.
Modules reference these constants instead of free-form strings. That keeps the
``action`` values stable and queryable.

``REVERTABLE_BUDGET_ACTIONS`` lists the budget mutations that the audit log can
revert. A revert deletes an additive operation, or restores the prior state that
audit ``data`` captured for an update. Deletes and assign or fiscal-year moves stay
out, because the platform cannot re-create them.
"""

from __future__ import annotations

from enum import StrEnum


class AuditAction(StrEnum):
    """Stable ``audit_entry.action`` keys.

    ``data`` of every entry carries id references, counts and metadata only, never
    raw PII, because the chain is append-only and a value in it can never be deleted.

    Attributes:
        LOGIN: A successful OIDC login. The actor is the principal, the target its
            ``principal`` row. ``data`` holds only ``{"method": "oidc"}``, never an IP
            address, a user agent or an e-mail. A refused login writes nothing. A
            magic-link redeem is not a login: it opens an applicant session for one
            application and has no principal.
        CONFIG_REVERT: Revert of a config change from the audit log, gated by
            ``org.audit.revert``. ``data`` carries the new revisionId. That new revision
            is itself revertable.
        MEETING_DELETE: Meeting deleted. A finalized meeting needs
            ``team.meeting.delete_final``.
        MEETING_UPDATE: A status change or a change of the date, the times or the
            protokollant, each as ``{"from": ..., "to": ...}``. The current agenda
            item and the beamer focus change many times in a meeting and are not
            recorded.
        AGENDA_ITEM_UPDATE: Names the changed fields, never the Markdown text. A body
            edit is recorded only after the close, as a correction of the minutes.
        AGENDA_ITEM_DONE: The done mark of an agenda item set ("TOP abhaken").
            ``data`` carries the agenda item id and, for a move to the next item,
            ``via: next``.
        ATTENDANCE_SET: Attendance set or reset by the meeting lead. ``data`` carries
            the principal id and the status before and after. It never carries the
            note, because the reason of an excuse is personal data. The own report of
            a member is not recorded.
        APPLICATION_DELETE: Irreversible admin delete. It cascades to PII, versions,
            status events, magic links, comments, budget entries and votes.
        APPLICATION_CREATE: ``data`` carries the type, the team, the initial state
            and whether the email still needs a confirmation.
        APPLICATION_CREATE_ON_BEHALF: Application captured for an applicant. The actor
            is the capturing person. ``data`` carries the applicant kind
            (``principal`` or ``guest``), the principal id of an account applicant,
            the received date, whether an intake note exists and whether a guest
            e-mail matched an active account (``matchedByEmail``).
        GUEST_APPLICATION_DISCARD: An application without a confirmed email was
            discarded after ``guest_application_settings.confirm_ttl_hours``.
            ``data`` carries the type, the team, the attachment count and the
            window.
        APPLICATION_OWNER_MATCH: A guest application whose e-mail was just confirmed
            went to the active account of that e-mail. The actor is
            ``system:email-login``. ``data`` carries the principal id and
            ``matchedByEmail: true``.
        APPLICATION_UPDATE: Application data edited (PATCH). ``data`` carries the new
            version number and the keys of the added, removed and changed fields,
            never a value, because a field value can hold PII. The version diff keeps
            the values.
        APPLICATION_ARCHIVE: Archive or unarchive. Both directions are recorded,
            because they change what the working list shows.
        APPLICATION_DECISION: Approval with deviations from a passed vote with a
            proposal or from a manual transition, or its undo by an audit revert of
            its status change (``reverted: true``). ``data`` carries the requested
            amount, the old and the new approved amount, the number of conditions and
            the vote and status-event ids, never the condition texts.
        APPLICATION_LINK_SET: The Vorgänger of an application set or changed. ``data``
            carries the new and the old Vorgänger id. No code writes it any more; the
            entries of the log keep it (spec 003523).
        APPLICATION_LINK_REMOVE: The Vorgänger of an application removed. ``data``
            carries the removed Vorgänger id. No code writes it any more; the entries
            of the log keep it (spec 003523).
        APPLICATION_OBSERVER_ADD: An observer added to an application. ``data``
            carries the observer id, never the e-mail address, because the chain
            cannot delete a value and an address is personal data.
        APPLICATION_OBSERVER_REMOVE: An observer removed, by the applicant or by the
            observer through the end link of a status mail (``via: endLink``).
            ``data`` carries the observer id, never the e-mail address.
        ATTACHMENT_UPLOAD: ``data`` names the application, or carries ``draft: true``
            for a draft upload of the wizard, plus whether a field key is set, the
            MIME type and the size. It never carries the file name, because a file
            name can hold PII. Quarantine and delete of a draft carry ``draft: true``
            too.
        COMMENT_UPDATE: Comment edited or removed in place. A comment keeps no version
            history, so the log is the only record of the change. ``data`` carries the
            application id, the visibility and the author kind, never the text.
        PROTOCOL_DELETE: Draft protocol removed. The route refuses to delete a
            finalized protocol, because it is a signed record.
        PROTOCOL_FINALIZE: Start of a finalization. ``data`` carries the meeting and
            the team. A failed render sets the protocol back to a draft, and a new
            finalization writes a new entry.
        PROTOCOL_PUBLICATION: A protocol held back from the public protocols page or
            released. ``data`` carries the meeting, the team and the old and new
            ``publicWithheld``.
        PROTOCOL_DRAFT_MAIL: The draft of a protocol sent to the members of the
            Team. ``data`` carries the meeting, the team and the number of
            recipients, never an address.
        PROTOCOL_SEND: A final protocol sent to its mailing list (spec 003019).
            ``data`` carries the meeting, the team and the number of recipients,
            never an address.
        PROTOCOL_APPROVAL: A final protocol marked as approved, or the mark removed.
            ``data`` carries the meeting, the team and the approving meeting
            (``approvedMeetingId``, null for a removed mark).
        PROTOCOL_REOPEN: A final protocol set back to draft before its approval
            (spec 000983). ``data`` carries the meeting and the Team.
        PROTOKOLLANT_HANDOVER: Handover of the minutes in a live meeting. ``data``
            carries the ``mode`` (``now``, ``next_item``, ``activate`` when an agenda
            move starts the planned period, ``cancel`` when the planned handover goes
            away), the principal ids ``from`` and ``to`` and the current agenda item.
        VOTE_DELETE: Vote removed from the database: a draft, a cancelled or a closed
            vote (spec 003140). ``data`` holds the references and the status; for a
            closed vote also the question, the result and the counts per option
            (spec 003143), never a voter.
        VOTE_CLOSE: ``data`` holds the result and the counts per option, never a
            voter.
        VOTE_CANCEL: ``data`` holds the reason: a person cancelled, or the application
            left the vote state.
        VOTE_BRANCH_BLOCKED: A close whose pass or fail transition did not fire (the
            guard failed, or the state has no such transition). The vote stays closed
            and the application stays in its state.
        VOTE_LOT_DRAWN: The platform drew the lot of an election tie. ``data`` carries
            the candidate ids (``among``, ``seats``, ``drawn``).
        VOTE_UPDATE: A prepared meeting vote (a draft) changed before it opened:
            its question, its rules, its candidates or its options. ``data`` carries
            the kind and the id references, never the question or a candidate name.
        POLL_CREATED: A poll ("Umfrage") was created, or (POLL_UPDATED) its question,
            options or end changed before the first answer. ``data`` carries the mode
            and the number of options. Open, close and cancel of a poll write
            VOTE_OPEN, VOTE_CLOSE and VOTE_CANCEL with ``kind: poll``.
        MEETING_PUBLIC_JOIN_CHANGED: Public meeting with a QR code; the meeting lead is
            the actor. The ``GUEST_*`` entries NEVER carry the name of a guest. A
            guest ballot writes VOTE_CAST with the actor ``guest:<meeting_guest.id>``
            and no choice.
        PAPERLESS_CONNECTION: A change of the Paperless connection or of the switch of
            the insert (spec 002531). ``data`` holds the address, the switch and whether
            the token changed, never the token.
        PAPERLESS_FILED: An old entry: the platform filed one document in Paperless.
            The platform files no document any more, so only old rows have it
            (spec 002531). The catalog keeps it, so the audit page names them.
        PAPERLESS_INSERTED: A person copied one Paperless document into a protocol text
            (spec 002528). The target is the stored PDF
            (``markdown_document``). ``data`` holds the Sitzung and the number of the
            Paperless document.
        PAPERLESS_IMPORTED: The scan import took or refused one Paperless document
            (spec 003471). The actor is ``system``. The target is the document of the
            platform, or the Paperless document of a refusal. ``data`` holds the number
            of the Paperless document, the result and the note of a refusal.
        PRETIX_CONNECTION: A change of the pretix connection or of its switches
            ((spec 003080), 003090). ``data`` holds the address, the
            organizer, the switches and whether the token changed, never the token.
        PRETIX_LINK: A person linked an Event to a pretix event, or changed its field
            `Einnahmen-Kostenstelle` (spec 003090). The target is the
            Event. ``data`` holds the slug of the pretix event and the cost centre.
        PRETIX_UNLINK: A person removed the link of an Event to its pretix event. The
            target is the Event. ``data`` holds the slug.
        MOLLIE_CONNECTION: A change of the Mollie connection or of its fields
            (spec 003092). ``data`` holds the cost centres and whether
            the token changed, never the token.
        ORDER_CREATE: A person created a Bestellung (F/finance/orders/002865). The target
            is the Bestellung (``order``). ``data`` holds the Antrag, the number and the
            new values.
        ORDER_UPDATE: A person changed fields of a Bestellung. ``data`` holds the old and
            the new values of the changed fields, so the entry is revertable.
        ORDER_STATUS: A person set the status of a Bestellung. ``data`` holds the old and
            the new status and dates, so the entry is revertable.
        STAFF_EMPLOYMENT: A person made, changed or deleted an employment, a value set,
            start values or an entitlement (spec 003629). The target is the employment.
            ``data`` holds ``op`` and never a kind of absence (spec 003627). No entry of
            the feature Personal is revertable.
        STAFF_ENTRY: A time entry was made, changed, deleted, clocked or ended.
        STAFF_ABSENCE: An absence was requested, entered, changed, decided, withdrawn or
            cancelled. ``data`` holds ``op`` and the span, never the kind or the remark.
        STAFF_MONTH: A month was closed, returned, signed off or corrected.
        STAFF_BALANCE: A correction of a balance was booked.
        STAFF_SETTINGS: A setting, a kind or a free day of the feature changed. The
            entry has no target.
        ORDER_DELETE: A person deleted a Bestellung. ``data`` holds its last values. A
            delete is not revertable.
        DOCUMENT_CREATE: A person made a document through the document service
            (spec 003314). The target is the document (``document``). ``data`` holds the
            number, the type, the edition and the source, never ``data`` of the dataset.
        DOCUMENT_UPLOAD: A person uploaded a PDF that became a new document. ``data``
            holds the number, the read source and the state of the signature.
        DOCUMENT_REPLACE: An upload or a new render added a version to a document.
            ``data`` holds the number, the version and the state of the signature.
        DOCUMENT_RESTORE: A person made an earlier version the current one. ``data``
            holds the old and the new version.
        DOCUMENT_UPDATE: A person changed the title or the source of a document. ``data``
            holds the old and the new values.
        DOCUMENT_DELETE: A person deleted a document. ``data`` holds the number and the
            type.
        DOCUMENT_TYPE_STATE: An admin switched a document form active or not active, or a
            document type was marked as deleted (spec 003314, 003372). The target is the
            type (``document_type``). A saved change of a type is a ``CONFIG_CHANGE`` with
            its revision (spec 003371).
        LINK_ADD: A link between two elements added through ``/api/links`` or with a new
            card (spec 002923). The target is the link. ``data`` holds
            both ends as ``{"kind", "id"}``, a Paperless end also with its ``number``,
            and for an OAuth token the ``grant`` (``{"id", "client"}``).
        LINK_REMOVE: A link removed through ``/api/links``, with the same ``data`` as
            ``LINK_ADD``.
        PII_EXPORT: GDPR export (Art. 15). ANONYMIZATION and the ``ERASURE_*`` entries
            cover erasure (Art. 17) and its request queue, RETENTION_ANONYMIZE covers
            retention (Art. 5(1)(e)).
        PRINCIPAL_MERGE: An admin merged an old principal into a new one. ``data``
            holds the two principal ids and the counts per area. The log rows of the
            old principal stay unchanged; the display resolves its ``sub`` through
            ``principal.merged_into``.
        PRINCIPAL_ACCESS_REVOKE: Revoke the rights of a person who no longer logs in.
            ``data`` holds the team ids, the removed SSO group names, the ids of the
            deleted role assignments, pool entries and revoked delegations, and the
            ``deactivate`` flag.
        BUDGET_NODE_CREATE: The ``BUDGET_*`` entries cover cost-center CRUD,
            allocation, bookings, transfers, invoices and moves of an application to
            another cost center or fiscal year. ``data`` carries ids and amounts.
        BUDGET_PLAN_VERSION_CREATE: The ``BUDGET_PLAN_*`` entries cover the
            Haushaltsplan: a new version, a state change of a version and a change of a
            line. ``data`` names the plan, the version and the amounts.
        BACKUP_CREATE: The ``BACKUP_*`` entries are gated by ``org.backup.manage``.
            ``data`` carries the backup id, the kind and size metadata, never archive
            contents. A restore replaces the database, so the BACKUP_RESTORE entry
            lands in the chain of the restored state, after the safety backup that the
            restore takes first.
        TEAM_INFO_UPDATE: A save of the Info tab of a team (``team.info.edit``). ``data``
            carries the team id, the new version, the length of the text and the number
            of links, never the text or a link.
        TEAM_NOTIFY: A message of a Team to its members (``team.member.notify``).
            ``data`` carries the team id, the subject and the number of recipients,
            never an address or the text.
    """

    LOGIN = "login"
    STATUS_CHANGE = "status_change"
    VOTE_CAST = "vote_cast"
    CONFIG_CHANGE = "config_change"
    CONFIG_ACTIVATION = "config_activation"
    CONFIG_REVERT = "config_revert"
    ROLE_CHANGE = "role_change"
    DELEGATION_GRANT = "delegation_grant"
    DELEGATION_REVOKE = "delegation_revoke"
    DELEGATION_USE = "delegation_use"
    DELEGATION_SUBSTITUTE_ADD = "delegation_substitute_add"
    DELEGATION_SUBSTITUTE_REMOVE = "delegation_substitute_remove"
    EXPORT = "export"
    MEETING_DELETE = "meeting_delete"
    MEETING_CREATE = "meeting_create"
    MEETING_UPDATE = "meeting_update"
    AGENDA_ITEM_ADD = "agenda_item_add"
    AGENDA_ITEM_UPDATE = "agenda_item_update"
    AGENDA_ITEM_REMOVE = "agenda_item_remove"
    AGENDA_REORDER = "agenda_reorder"
    AGENDA_ITEM_DONE = "agenda_item_done"
    AGENDA_ITEM_REOPENED = "agenda_item_reopened"
    ATTENDANCE_SET = "attendance_set"
    ATTENDANCE_RESET = "attendance_reset"
    APPLICATION_DELETE = "application_delete"
    APPLICATION_CREATE = "application_create"
    APPLICATION_CREATE_ON_BEHALF = "application_create_on_behalf"
    GUEST_APPLICATION_DISCARD = "guest_application_discard"
    APPLICATION_OWNER_MATCH = "application_owner_match"
    APPLICATION_UPDATE = "application_update"
    APPLICATION_TYPE_CHANGE = "application_type_change"
    APPLICATION_ARCHIVE = "application_archive"
    APPLICATION_UNARCHIVE = "application_unarchive"
    APPLICATION_DECISION = "application_decision"
    APPLICATION_LINK_SET = "application_link_set"
    APPLICATION_LINK_REMOVE = "application_link_remove"
    APPLICATION_OBSERVER_ADD = "application_observer_add"
    APPLICATION_OBSERVER_REMOVE = "application_observer_remove"
    WEBHOOK_CONFIG = "webhook_config"
    ATTACHMENT_UPLOAD = "attachment_upload"
    ATTACHMENT_QUARANTINE = "attachment_quarantine"
    ATTACHMENT_DELETE = "attachment_delete"
    COMMENT_UPDATE = "comment_update"
    COMMENT_DELETE = "comment_delete"
    PROTOCOL_DELETE = "protocol_delete"
    PROTOCOL_FINALIZE = "protocol_finalize"
    PROTOCOL_PUBLICATION = "protocol_publication"
    PROTOCOL_DRAFT_MAIL = "protocol_draft_mail"
    PROTOCOL_SEND = "protocol_send"
    PROTOCOL_APPROVAL = "protocol_approval"
    PROTOCOL_REOPEN = "protocol_reopen"
    PROTOKOLLANT_HANDOVER = "protokollant_handover"
    VOTE_DELETE = "vote_delete"
    VOTE_OPEN = "vote_open"
    VOTE_CLOSE = "vote_close"
    VOTE_CANCEL = "vote_cancel"
    VOTE_BRANCH_BLOCKED = "vote_branch_blocked"
    VOTE_LOT_DRAWN = "vote_lot_drawn"
    VOTE_UPDATE = "vote_update"
    POLL_CREATED = "poll_created"
    POLL_UPDATED = "poll_updated"
    MEETING_PUBLIC_JOIN_CHANGED = "meeting_public_join_changed"
    MEETING_JOIN_CODE_ROTATED = "meeting_join_code_rotated"
    GUEST_ADMITTED = "guest_admitted"
    GUEST_REJECTED = "guest_rejected"
    GUEST_REMOVED = "guest_removed"
    GUEST_RENAMED = "guest_renamed"
    GUEST_ADMIT_ALL = "guest_admit_all"
    PII_EXPORT = "pii_export"
    ANONYMIZATION = "anonymization"
    ERASURE_REQUESTED = "erasure_requested"
    ERASURE_EXECUTED = "erasure_executed"
    ERASURE_REJECTED = "erasure_rejected"
    PRINCIPAL_ERASED = "principal_erased"
    PRINCIPAL_MERGE = "principal_merge"
    PRINCIPAL_ACCESS_REVOKE = "principal_access_revoke"
    RETENTION_ANONYMIZE = "retention_anonymize"
    BUDGET_NODE_CREATE = "budget_node_create"
    BUDGET_NODE_UPDATE = "budget_node_update"
    BUDGET_NODE_DELETE = "budget_node_delete"
    BUDGET_FISCAL_YEAR_CREATE = "budget_fiscal_year_create"
    BUDGET_FISCAL_YEAR_UPDATE = "budget_fiscal_year_update"
    BUDGET_FISCAL_YEAR_DELETE = "budget_fiscal_year_delete"
    BUDGET_FISCAL_YEAR_CLOSE = "budget_fiscal_year_close"
    BUDGET_FISCAL_YEAR_REOPEN = "budget_fiscal_year_reopen"
    BUDGET_ALLOCATION_SET = "budget_allocation_set"
    BUDGET_EXPENSE_CREATE = "budget_expense_create"
    BUDGET_EXPENSE_UPDATE = "budget_expense_update"
    BUDGET_EXPENSE_DELETE = "budget_expense_delete"
    BUDGET_TRANSFER_CREATE = "budget_transfer_create"
    BUDGET_INVOICE_CREATE = "budget_invoice_create"
    BUDGET_INVOICE_UPDATE = "budget_invoice_update"
    BUDGET_INVOICE_DELETE = "budget_invoice_delete"
    BUDGET_ASSIGN = "budget_assign"
    BUDGET_MOVE_FISCAL_YEAR = "budget_move_fiscal_year"
    BUDGET_SIDE_SET = "budget_side_set"
    BUDGET_PLAN_SWITCH = "budget_plan_switch"
    BUDGET_PLAN_VERSION_CREATE = "budget_plan_version_create"
    BUDGET_PLAN_VERSION_DELETE = "budget_plan_version_delete"
    BUDGET_PLAN_STATE = "budget_plan_state"
    BUDGET_PLAN_STATE_SET = "budget_plan_state_set"
    BUDGET_PLAN_STEPS_SET = "budget_plan_steps_set"
    BUDGET_PLAN_STEP = "budget_plan_step"
    BUDGET_PLAN_STEP_REQUEST = "budget_plan_step_request"
    BUDGET_PLAN_STEP_VOTE = "budget_plan_step_vote"
    BUDGET_PLAN_LINE_SET = "budget_plan_line_set"
    BACKUP_CREATE = "backup_create"
    BACKUP_DELETE = "backup_delete"
    BACKUP_EXPORT = "backup_export"
    BACKUP_IMPORT = "backup_import"
    BACKUP_RESTORE = "backup_restore"
    TEAM_NOTIFY = "team_notify"
    TEAM_INFO_UPDATE = "team_info_update"
    PAPERLESS_CONNECTION = "paperless_connection"
    PAPERLESS_FILED = "paperless_filed"
    PAPERLESS_INSERTED = "paperless_inserted"
    PAPERLESS_IMPORTED = "paperless_imported"
    PRETIX_CONNECTION = "pretix_connection"
    PRETIX_LINK = "pretix_link"
    PRETIX_UNLINK = "pretix_unlink"
    MOLLIE_CONNECTION = "mollie_connection"
    ORDER_CREATE = "order_create"
    ORDER_UPDATE = "order_update"
    ORDER_STATUS = "order_status"
    ORDER_DELETE = "order_delete"
    STAFF_EMPLOYMENT = "staff_employment"
    STAFF_ENTRY = "staff_entry"
    STAFF_ABSENCE = "staff_absence"
    STAFF_MONTH = "staff_month"
    STAFF_BALANCE = "staff_balance"
    STAFF_SETTINGS = "staff_settings"
    DOCUMENT_CREATE = "document_create"
    DOCUMENT_UPLOAD = "document_upload"
    DOCUMENT_REPLACE = "document_replace"
    DOCUMENT_RESTORE = "document_restore"
    DOCUMENT_UPDATE = "document_update"
    DOCUMENT_DELETE = "document_delete"
    DOCUMENT_TYPE_STATE = "document_type_state"
    LINK_ADD = "link_add"
    LINK_REMOVE = "link_remove"


REVERTABLE_BUDGET_ACTIONS: frozenset[AuditAction] = frozenset(
    {
        AuditAction.BUDGET_NODE_CREATE,
        AuditAction.BUDGET_NODE_UPDATE,
        AuditAction.BUDGET_ALLOCATION_SET,
        AuditAction.BUDGET_TRANSFER_CREATE,
        AuditAction.BUDGET_EXPENSE_CREATE,
        AuditAction.BUDGET_EXPENSE_UPDATE,
    }
)

#: The writes of a Bestellung that the audit log can take back (F/finance/orders/002865).
REVERTABLE_ORDER_ACTIONS: frozenset[AuditAction] = frozenset(
    {AuditAction.ORDER_UPDATE, AuditAction.ORDER_STATUS}
)
