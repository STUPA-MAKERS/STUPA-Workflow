---
name: be-privacy
description: DSGVO/GDPR backend — erasure-request queue (Art. 17), application anonymization, principal erasure, Auskunft XLSX export (Art. 15), and the global retention-months setting under /admin/privacy. Use when working on data erasure, anonymization, PII export, ErasureRequest/PrivacySettings, or privacy.manage in backend/app/modules/privacy.
---

# Privacy / DSGVO — `backend/app/modules/privacy`

**Does:** Implements GDPR data-subject rights. An erasure-request queue (Art. 17) anonymizes applications or erases principals. A personal-data export (Auskunft, Art. 15) returns XLSX. The module also holds a platform-wide retention default, and it audits every admin action.

**Key files:**
- `models.py` — `PrivacySettings` (singleton id=1) + `ErasureRequest` ORM models.
- `schemas.py` — camelCase Pydantic out/in models (`ErasureRequestOut`, `ErasureRejectBody`, `PrivacySettingsOut/Update`). It also defines the `SubjectType`/`ErasureStatus` literals.
- `service.py` — `PrincipalService.erase`, `ErasureRequestService` (create/list/execute/reject), `PrivacySettingsService`, `AuskunftService.collect`.
- `router.py` — `/admin/privacy` admin router, gated by `privacy.manage`.
- `paperless.py` — the Paperless documents that an erasure and the export name (spec 002532, 002533): `documents_of_requests`, `documents_of_principal`, `documents_of_email`, `export_rows`. The documents of a person are the filed documents of the Anträge whose applicant has the address. The platform deletes none of them. The router reads them BEFORE an erasure that removes the address.

**Domain / data model:**
- `privacy_settings` — single row, `id=1` (CheckConstraint `id = 1`), plus `default_retention_months` (server_default 24, min 1). Admins maintain it as the data protection officer (DSB) placeholder.
- `erasure_request` — UUID PK + `created_at`. Columns: `subject_type` ∈ {`applicant`,`principal`}, `application_id`/`principal_id` FKs `ON DELETE SET NULL`, `email` (CITEXT), `status` ∈ {`open`,`executed`,`rejected`} (server_default `open`, indexed), `requested_by`, `handled_by`, `handled_at`, `reason`. The FKs use SET NULL so the queue row survives as proof after a hard delete of the subject. The service captures `email` before anonymization for the confirmation mail.
- Status machine: `open → executed | rejected`. Only an `open` row may transition. Any other status raises `ConflictError code=erasure_not_open`.
- **applicant** erasure → `ApplicationsService.anonymize`. It sets the PII to NULL, sets `Applicant.anonymized_at`, and drops the attachments plus their storage objects. The application row stays.
- **principal** erasure → `PrincipalService.erase`. It sets email/display_name/calendar_token/oidc_groups to NULL, sets `active=False`, and deletes the `AuthSession` rows. It also sets `meeting_attendance.note` (the reason of an excuse) to NULL. The attendance status stays, because the protocols carry it. The update touches only rows `WHERE note IS NOT NULL`, so an older `(self, absent)` row does not meet the NOT VALID self-status check. It keeps `sub` as a pseudonym for the audit chain and the Keycloak link. Deletion of the Keycloak user itself happens out of band.
- **Election candidacies:** `PrincipalService.erase` calls `voting.erasure.erase_candidacies` and `protocol.erasure.erase_candidate_names` in the same transaction (no own audit entry; `principal_erased` covers it). A candidacy is found by `principalId` only (a name-only candidate never matches): the erased id plus every account whose `merged_into` names it (the merge does not rewrite `principalId` in `vote.config`). The name becomes `Gelöscht` (`ERASED_CANDIDATE_NAME`) unless a closed round of the same election (first round plus its runoffs) elected the principal; an open election, a pending lot or a pending runoff counts as not elected. Candidate ids, `principalId`, ballots and `election_result` stay, so the tally does not change. The election rows are locked `FOR UPDATE`, and the select repeats (bounded, `_MAX_PASSES`) until it finds no new round, so a runoff that a parallel `create_runoff` committed while the select waited is not missed. In `protocol.markdown` and the agenda item bodies, a callout changes only when all its lines equal the old callout of that election (the head line alone is ambiguous: two elections can share the question); the next callout marker ends a block; an edited callout stays; a stored PDF does not change.

- **Guests of a public meeting** have no account and no export path. Data minimization instead: leaving or withdrawing sets `meeting_guest.display_name` to NULL at once; the close of the meeting deletes the requests that never got admitted and every token hash and pseudonymizes the admitted guests (`GuestService.purge_on_close`); `ProtocolService.start_finalize` pseudonymizes all guests again of the meeting ("Gast 1 … n", `GuestService.pseudonymize`). The audit log holds guest ids only.

**API surface:**
- `GET /api/admin/privacy/erasures?status=` — erasure queue, newest first.
- `POST /api/admin/privacy/erasures/{id}/execute` — run erasure (anonymize/erase), atomic with status flip.
- `POST /api/admin/privacy/erasures/{id}/reject` — reject with `reason`.
- `POST /api/admin/privacy/principals/{id}/erase` — direct principal erasure (200, `{paperlessDocuments}`).
- `paperlessDocuments` (`documentId`, `title`, `url`, `filedAt`) is also a field of each erasure request (list, execute) and of the `erase-email` answer. The export has the sheet `Paperless-Dokumente`.
- `POST /api/admin/privacy/erase-email` `{email}` — direct erasure of an address without an account (`erase_email`): applicant anonymization of every application under the address. Answers `{applications, principalId}`; an account under the address stays (erase it with the route above). The `erasure_executed` audit entry has `target_type="email"`, no `target_id` and only the counts, because the address is the data that goes.
- Auskunft export: the sheet "To-Dos" holds the description of the cards that the subject created. The sheets "Kommentare" and "To-Do-Kommentare" name the comment files ("Anhänge"). The principal erasure also deletes the comment files of the personal to-do board. Their objects go only after the commit: `erase` removes them itself with `commit=True`; with `commit=False` it collects the keys in `PrincipalService.storage_keys`, and `ErasureRequestService.execute` calls `files.remove_objects` after its commit.
- `GET /api/admin/privacy/export?email=` — Art. 15 personal-data export as XLSX (the principal sheet takes the live account of the address: not merged, then active, then the newest login; a merged old account keeps its email) (applicants, applications+`data`, submission-version history, principal row, visible comments, attachment metadata, and the sheet `Anwesenheit`: the meeting attendance of the principal with status, source and the reason of an excuse). The `pii_export` audit entry counts the rows per kind (`attendance` included).
- `GET|PUT /api/admin/privacy/settings` — global retention default.
- The public entry point lives in **be-applications**: `POST /api/applications/{id}/erasure-request` (202). Applicant self-service (magic-link, creator, or authorized reader) creates an `open` queue row. `require_app_read` gates it, not `privacy.manage`.

**Conventions & gotchas:**
- All routes require permission `privacy.manage` (`require_principal`) except the public erasure-request creation in be-applications.
- Services NEVER send mail. The router or the worker fires `notify_erasure_{requested,executed,rejected}` best-effort via `BackgroundTasks` **after** the commit (`privacy/mails.py` for executed and rejected, `applications/erasure_mail.py` for requested, `mail_queue_from_pool`).
- `execute`/`erase` call inner services with `commit=False` so anonymization + status change land in **one transaction**.
- `auskunft` writes its own `AuditAction.PII_EXPORT` entry with the queried email as `target_id`. The trail must stay traceable to WHOSE data left the platform (Art. 30 accountability). Other audited actions: `ERASURE_REQUESTED/EXECUTED/REJECTED`, `ANONYMIZATION`, `PRINCIPAL_ERASED`.
- `ErasureRequestService.create` validates the subject↔id pairing (`ValidationProblem`), checks the application up-front (404 not 500), and copies the applicant email before the erasure sets it to NULL.
- If a migration seed is missing, `PrivacySettingsService.get` seeds the id=1 row itself.
- The Auskunft export resolves the i18n type and state labels via `_i18n` (locale → `de` → `en` fallback).
- **Markdown images are not covered (follow-up needed).** An image of a Markdown text (`markdown_image`, be-media) is not deleted with its text, and the erasure, the anonymization and the Auskunft export do not touch it. The table has no uploader column, so nothing links an image to a person. A deletion of unreferenced images and an erasure path are open work.

**Related:** be-applications, be-audit, be-files, be-notifications, be-auth
