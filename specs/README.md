# Specs

The binding rules of this project. The kind folders of `specs/` hold the rules of the project, `specs/.upstream/` the rules of different repositories and `specs/.templates/` the templates. The command `spezi install` writes this file. Do not change it by hand (spec github.com/frederikbeimgraben/spezi:000007).

A new spec starts with `spezi new <kind> <area>/<topic> <name> "<title>" --scope <path>` (spec github.com/frederikbeimgraben/spezi:000008).

## Tree

```
specs/
  requirements/
    functional/
      administration/  accounts, admin, audit, backups, files, offices, privacy, staff, translations
      applications/    applications, dashboard, flow, forms
      collaboration/   activity, committees, events, graph, links, notifications, search, teams, tickets, todos, web-links
      finance/         budget, invoices, orders
      integrations/    documents, external, mcp, mollie, nextcloud, paperless, pretix, ticket-mail, webhooks
      meetings/        calendar, delegations, meetings, protocols, voting
      organisation/    model
      public/          public-pages
    non-functional/
      accessibility/  documents, interaction, language, perception, statement
      compatibility/  deploy, links, pwa
      performance/    loading, rendering
      privacy/        personal-data
      security/       access, files, integrity, network
      usability/      controls, layout
  protocols/
    integrations/  webhooks
  structures/
    backend/  layers, lifecycles, models, organisation
    deploy/   stack
  style/
    backend/   database, functional, python
    docs/      uml
    frontend/  angular, functional
    shared/    api, functional, git, naming, testing, tooling
    specs/     content, format, protocols, structure
  .upstream/
    github.com/STUPA-MAKERS/ui-kit/
    github.com/frederikbeimgraben/spezi/
    github.com/frederikbeimgraben/spezi-functional/
    github.com/frederikbeimgraben/spezi-python/
```

## Index

| ID | Title | Status |
| --- | --- | --- |
| [000154](requirements/functional/administration/accounts/000154_roles-from-oidc.md) | A membership has a fixed list of write paths | approved |
| [000155](requirements/functional/administration/accounts/000155_admin-role.md) | The admin role has every permission | replaced |
| [000156](requirements/functional/administration/accounts/000156_login-lifetime.md) | Login lifetime is an admin setting | approved |
| [000157](requirements/functional/administration/accounts/000157_account-merge.md) | An admin merges two accounts | approved |
| [000158](requirements/functional/administration/accounts/000158_revoke-without-login.md) | Memberships from the IdP can be ended without a login | approved |
| [000159](requirements/functional/administration/accounts/000159_ohne-namen.md) | An account without a name shows Ohne Namen | approved |
| [000160](requirements/functional/administration/accounts/000160_membership-sync.md) | Membership sync deletes rows without history | replaced |
| [000265](requirements/functional/administration/accounts/000265_refused-logins.md) | A deactivated or merged account cannot log in | approved |
| [000266](requirements/functional/administration/accounts/000266_member-role.md) | Every user holds the member role | replaced |
| [000267](requirements/functional/administration/accounts/000267_gremium-rights.md) | Gremium rights come only from the membership | replaced |
| [000268](requirements/functional/administration/accounts/000268_magic-link-lifetime.md) | A magic link is valid until an event ends it | approved |
| [000269](requirements/functional/administration/accounts/000269_applicant-edit.md) | An applicant session can edit | approved |
| [000270](requirements/functional/administration/accounts/000270_return-to.md) | The login returns to the page | approved |
| [000271](requirements/functional/administration/accounts/000271_sso-logout.md) | The logout ends the SSO session | approved |
| [000334](requirements/functional/administration/accounts/000334_avatar-proxy.md) | Avatars come through the platform | approved |
| [000422](requirements/functional/administration/accounts/000422_erase-account-action.md) | An account can be erased from the user list | replaced |
| [000439](requirements/functional/administration/accounts/000439_merge-conflicts.md) | A merge combines duplicates and stops at a conflict | approved |
| [000440](requirements/functional/administration/accounts/000440_merged-account-row.md) | A merged account stays as a locked row | approved |
| [000455](requirements/functional/administration/accounts/000455_session-idp-check.md) | A long session is checked at the IdP again | approved |
| [000583](requirements/functional/administration/accounts/000583_email-login.md) | An applicant logs in with an e-mail link | approved |
| [000584](requirements/functional/administration/accounts/000584_email-login-account-address.md) | An account address gets the applicant view only | approved |
| [000585](requirements/functional/administration/accounts/000585_email-login-link-lifetime.md) | A login link works once and ends after a fixed time | approved |
| [000586](requirements/functional/administration/accounts/000586_email-login-confirms.md) | The e-mail login confirms the open guest Anträge of the address | approved |
| [000587](requirements/functional/administration/accounts/000587_email-login-account-owner.md) | A confirmed guest Antrag of an account address belongs to the account | approved |
| [000630](requirements/functional/administration/accounts/000630_link-terms.md) | A magic link opens one Antrag, a login link opens an address | approved |
| [001095](requirements/functional/administration/accounts/001095_account-name.md) | The account on the login names the short name | approved |
| [001120](requirements/functional/administration/accounts/001120_profile-page.md) | The account area has a profile page with the SSO claims | approved |
| [001121](requirements/functional/administration/accounts/001121_profile-token-claims.md) | The profile page hides the claims of the token itself | approved |
| [001122](requirements/functional/administration/accounts/001122_profile-gravatar-link.md) | The profile picture links to Gravatar | approved |
| [000161](requirements/functional/administration/admin/000161_crud-complete.md) | Every entity has create, read, update and delete | approved |
| [000162](requirements/functional/administration/admin/000162_cd-variant-delete.md) | A CD variant in use is not deleted | approved |
| [000163](requirements/functional/administration/admin/000163_audit-revert.md) | The audit revert reverses effects, never entries | approved |
| [000164](requirements/functional/administration/admin/000164_translations.md) | Admins edit UI texts and add languages | replaced |
| [000166](requirements/functional/administration/admin/000166_dsgvo-delete.md) | A privacy erasure starts from Benutzer | approved |
| [000368](requirements/functional/administration/admin/000368_role-keys.md) | Role keys are fixed lower case | approved |
| [000369](requirements/functional/administration/admin/000369_page-permissions.md) | Each admin page needs a permission | approved |
| [000370](requirements/functional/administration/admin/000370_self-lockout.md) | An admin cannot deactivate the own account | approved |
| [000371](requirements/functional/administration/admin/000371_repin-by-key.md) | A flow save moves Anträge by state key | approved |
| [000383](requirements/functional/administration/admin/000383_revert-forward.md) | A config revert goes forward | approved |
| [000405](requirements/functional/administration/admin/000405_revert-permissions.md) | A revert needs the right of the original change | approved |
| [000638](requirements/functional/administration/admin/000638_admin-menu-icons.md) | Each entry of the admin menu has its own icon | approved |
| [000756](requirements/functional/administration/admin/000756_feature-switches.md) | An admin switches each feature on and off | approved |
| [000757](requirements/functional/administration/admin/000757_feature-off-server.md) | A feature that is off is closed on the server | approved |
| [000758](requirements/functional/administration/admin/000758_feature-off-ui.md) | A feature that is off does not show in the UI | approved |
| [000759](requirements/functional/administration/admin/000759_feature-keeps-data.md) | A switch keeps the data of the feature | approved |
| [000760](requirements/functional/administration/admin/000760_feature-dependencies.md) | A feature that needs another feature goes off with it | approved |
| [000761](requirements/functional/administration/admin/000761_feature-in-use.md) | A feature in use by the Antrag flow cannot go off | approved |
| [000762](requirements/functional/administration/admin/000762_features-page.md) | The admin page Funktionen holds the feature switches | approved |
| [000891](requirements/functional/administration/admin/000891_export-logo.md) | Exported PDFs carry the export logo of the branding | approved |
| [000892](requirements/functional/administration/admin/000892_pdf-footer-graphic.md) | Every PDF carries the footer graphic of the branding | approved |
| [000906](requirements/functional/administration/admin/000906_gremium-defaults.md) | A team starts its meetings with the meeting defaults | approved |
| [000917](requirements/functional/administration/admin/000917_meeting-periods.md) | The meeting settings hold the periods of the Geschäftsordnung | approved |
| [000942](requirements/functional/administration/admin/000942_periods-fixed-at-start.md) | A changed period does not reach a started case | approved |
| [000980](requirements/functional/administration/admin/000980_embedded-pdfs-follow-sitzungen.md) | The embedded PDFs belong to the feature Sitzungen | approved |
| [001005](requirements/functional/administration/admin/001005_pdf-default-preview.md) | The branding page shows the built-in PDF graphics | removed |
| [001090](requirements/functional/administration/admin/001090_page-head-branding.md) | The page head follows the branding before any script runs | approved |
| [001091](requirements/functional/administration/admin/001091_link-preview-image.md) | The link preview shows the Bildmarke | approved |
| [001092](requirements/functional/administration/admin/001092_app-icons-from-bildmarke.md) | The app icons follow the Bildmarke | approved |
| [001093](requirements/functional/administration/admin/001093_branding-description.md) | The branding holds the description of the platform | approved |
| [001230](requirements/functional/administration/admin/001230_platform-name-from-branding.md) | Every visible name of the platform comes from the branding | approved |
| [001231](requirements/functional/administration/admin/001231_seeded-mail-subject-branding.md) | The seeded subject of the access link mail names the branding | approved |
| [002601](requirements/functional/administration/admin/002601_gremien-page-opens-asked-row.md) | The admin page of the teams opens and shows the team of the link | removed |
| [002620](requirements/functional/administration/admin/002620_users-no-group-mapping-link.md) | Benutzer and Teams have no link to the tab Zuordnungen | approved |
| [002691](requirements/functional/administration/admin/002691_admin-list-search.md) | The search of a Verwaltung list finds the text of a row | approved |
| [002693](requirements/functional/administration/admin/002693_audit-log-search.md) | The Audit-Log searches on the server | approved |
| [003017](requirements/functional/administration/admin/003017_permission-names.md) | Every organisation permission has a German and an English name | approved |
| [003018](requirements/functional/administration/admin/003018_roles-page-permission-names.md) | The page of a role shows the name of a permission with its key | approved |
| [003035](requirements/functional/administration/admin/003035_status-lists.md) | The statuses of an element are a list in the admin configuration | approved |
| [003036](requirements/functional/administration/admin/003036_status-phases.md) | Each status has the kind open, done or void | approved |
| [003037](requirements/functional/administration/admin/003037_status-date.md) | A status of a Bestellung can set a date | removed |
| [003038](requirements/functional/administration/admin/003038_status-delete.md) | A status in use is deleted only with a replacement | approved |
| [003039](requirements/functional/administration/admin/003039_status-start-values.md) | The status lists start with the statuses of today | approved |
| [003040](requirements/functional/administration/admin/003040_status-editor.md) | The pages Bestellzustände and Veranstaltungszustände edit a list without a sequence | approved |
| [003280](requirements/functional/administration/admin/003280_report-link.md) | Problem melden opens a configured address | approved |
| [003285](requirements/functional/administration/admin/003285_statute-rules-in-settings.md) | The meeting settings hold the rules of the statute | approved |
| [003381](requirements/functional/administration/admin/003381_gremium-chair-role.md) | A team can name its Vorsitz role | approved |
| [003394](requirements/functional/administration/admin/003394_link-hosts-page.md) | The admin page Link-Hosts holds the allowed hosts of web links | approved |
| [003440](requirements/functional/administration/admin/003440_status-chip.md) | The chip Status of a list shows the statuses of its status list | approved |
| [003580](requirements/functional/administration/admin/003580_admin-statuses.md) | org.admin.status.manage edits each status list | approved |
| [003581](requirements/functional/administration/admin/003581_admin-integrations.md) | org.admin.integration.manage opens each page of a connection to a different system | approved |
| [003591](requirements/functional/administration/admin/003591_team-permission-names.md) | Every team permission has a German and an English name | approved |
| [000291](requirements/functional/administration/audit/000291_record-in-tx.md) | An audit entry is written in the same transaction | approved |
| [000292](requirements/functional/administration/audit/000292_chain-check.md) | The audit chain is checked every night | approved |
| [000293](requirements/functional/administration/audit/000293_three-permissions.md) | Read, check and revert are separate permissions | replaced |
| [000294](requirements/functional/administration/audit/000294_resolved-names.md) | The audit log shows names | approved |
| [003594](requirements/functional/administration/audit/003594_audit-view.md) | org.audit.view reads the audit log and starts a chain check | approved |
| [000300](requirements/functional/administration/backups/000300_web-ui.md) | Backups run from the web UI | approved |
| [000301](requirements/functional/administration/backups/000301_archive-content.md) | A backup holds the database and the attachments, encrypted | approved |
| [000302](requirements/functional/administration/backups/000302_pre-restore.md) | A restore first saves the current state | approved |
| [000303](requirements/functional/administration/backups/000303_confirm-restore.md) | A restore needs the word RESTORE | approved |
| [000465](requirements/functional/administration/backups/000465_backup-retention.md) | Backups keep a fixed count and cap uploads | approved |
| [000167](requirements/functional/administration/files/000167_ascii-names.md) | Storage names replace non-ASCII characters | approved |
| [000168](requirements/functional/administration/files/000168_confirm-delete.md) | Every attachment delete is confirmed | approved |
| [000169](requirements/functional/administration/files/000169_drop-files.md) | Attachments can be dropped | approved |
| [000339](requirements/functional/administration/files/000339_size-limit.md) | An attachment is at most 10 MiB | approved |
| [000340](requirements/functional/administration/files/000340_quarantine.md) | An unscanned file is not served | approved |
| [000341](requirements/functional/administration/files/000341_file-access.md) | File access follows the access to the Antrag | approved |
| [000342](requirements/functional/administration/files/000342_drafts.md) | Wizard uploads are drafts | approved |
| [000464](requirements/functional/administration/files/000464_draft-caps.md) | Wizard drafts are capped and expire | approved |
| [003504](requirements/functional/administration/offices/003504_role-source.md) | A role has the source oidc or manual | approved |
| [003505](requirements/functional/administration/offices/003505_holder-limit.md) | A manual role can have a holder limit | approved |
| [003506](requirements/functional/administration/offices/003506_assign-office.md) | org.admin.office.assign and team.role.manage assign a manual role | approved |
| [003507](requirements/functional/administration/offices/003507_office-term.md) | A membership has a term | approved |
| [003508](requirements/functional/administration/offices/003508_manual-role-equal.md) | A manual role acts like a role from an OIDC group | replaced |
| [003509](requirements/functional/administration/offices/003509_office-effect.md) | A change of a membership acts without a new login | approved |
| [003510](requirements/functional/administration/offices/003510_office-read.md) | The API answers the memberships and the holders of a role | approved |
| [003511](requirements/functional/administration/offices/003511_office-merge-erase.md) | A merge of accounts joins the memberships | approved |
| [003512](requirements/functional/administration/offices/003512_default-term-end.md) | A manual role can have a default end of the term | approved |
| [003541](requirements/functional/administration/offices/003541_role-delete-memberships.md) | A role with a membership is not deleted | approved |
| [003544](requirements/functional/administration/offices/003544_role-delete-references.md) | A role that a configuration names is not deleted | approved |
| [003547](requirements/functional/administration/offices/003547_admin-role-assign.md) | Only org.admin.role.manage assigns a role with an admin permission | approved |
| [003548](requirements/functional/administration/offices/003548_no-own-office.md) | A person with org.admin.office.assign does not assign a role to the own account | approved |
| [003549](requirements/functional/administration/offices/003549_holders-section.md) | The row menu of a role opens the page of its holders | approved |
| [003550](requirements/functional/administration/offices/003550_membership-overlap.md) | Two memberships of one person in one role do not overlap | approved |
| [003551](requirements/functional/administration/offices/003551_membership-audit.md) | Each change of a membership by hand is in the audit log and can be reverted | approved |
| [003552](requirements/functional/administration/offices/003552_membership-removal.md) | The removal of a running membership sets its end to yesterday | approved |
| [003553](requirements/functional/administration/offices/003553_role-source-change.md) | A change of the source of a role needs a role without valid holders | approved |
| [003554](requirements/functional/administration/offices/003554_mcp-reads-only.md) | The MCP only reads teams, roles and holders | approved |
| [003558](requirements/functional/administration/offices/003558_membership-erasure.md) | The erasure of an account keeps its memberships as history | approved |
| [000457](requirements/functional/administration/privacy/000457_erasure-request.md) | An applicant can request the erasure of an Antrag | approved |
| [000458](requirements/functional/administration/privacy/000458_data-export.md) | The data export is an audited XLSX | approved |
| [002532](requirements/functional/administration/privacy/002532_erasure-lists-paperless.md) | An erasure names the filed Paperless documents | removed |
| [002533](requirements/functional/administration/privacy/002533_export-names-paperless.md) | The data export names the filed Paperless documents | removed |
| [002747](requirements/functional/administration/privacy/002747_erasure-lists-ticket-mails.md) | An erasure names the mails that stay on the mail server | removed |
| [002748](requirements/functional/administration/privacy/002748_export-holds-mail-tickets.md) | The data export holds the mail tickets of the addresses of the person | removed |
| [003358](requirements/functional/administration/privacy/003358_erasure-keeps-documents.md) | An erasure keeps the documents and names them | approved |
| [003367](requirements/functional/administration/privacy/003367_erasure-document-delete.md) | A person with org.privacy.erase deletes a document that an erasure names | approved |
| [003584](requirements/functional/administration/privacy/003584_privacy-permissions.md) | org.privacy.erase, org.privacy.export and org.admin.privacy.manage split the privacy rights | approved |
| [003600](requirements/functional/administration/staff/003600_feature-switch.md) | The feature Personal has a switch that starts off | approved |
| [003601](requirements/functional/administration/staff/003601_permissions.md) | Three permissions and the employment open the feature | approved |
| [003602](requirements/functional/administration/staff/003602_read-scope.md) | Each person reads only the own part of the data | approved |
| [003603](requirements/functional/administration/staff/003603_no-own-decision.md) | Nobody decides on the own data | approved |
| [003604](requirements/functional/administration/staff/003604_employment.md) | An employment has values that are valid from a date | approved |
| [003605](requirements/functional/administration/staff/003605_time-entry.md) | A day has time entries | approved |
| [003606](requirements/functional/administration/staff/003606_clock.md) | An employee clocks in and out | approved |
| [003607](requirements/functional/administration/staff/003607_sums.md) | The platform calculates IST, SOLL and difference | approved |
| [003608](requirements/functional/administration/staff/003608_free-days.md) | A list of free days lowers the SOLL, and a region only fills it | approved |
| [003609](requirements/functional/administration/staff/003609_marks.md) | A day with a possible breach gets a mark without a text of the code | approved |
| [003610](requirements/functional/administration/staff/003610_absence-kinds.md) | The kinds of absence are a list with an effect | approved |
| [003611](requirements/functional/administration/staff/003611_absence-span.md) | An absence has a span and half days | approved |
| [003612](requirements/functional/administration/staff/003612_request.md) | An absence of a kind with a decision starts as a request | approved |
| [003613](requirements/functional/administration/staff/003613_cancel.md) | An approved absence can be cancelled | approved |
| [003614](requirements/functional/administration/staff/003614_over-balance.md) | A request beyond the balance is allowed and gets a mark | approved |
| [003615](requirements/functional/administration/staff/003615_entered-absence.md) | An absence of a kind without a decision is entered and has no cause | approved |
| [003616](requirements/functional/administration/staff/003616_balances.md) | Remaining vacation carries over, and a correction needs a reason | approved |
| [003617](requirements/functional/administration/staff/003617_partial-year.md) | The entitlement of a partial year is a proposal | approved |
| [003618](requirements/functional/administration/staff/003618_start-values.md) | An employment has start values | approved |
| [003619](requirements/functional/administration/staff/003619_month-close.md) | The employee closes a month | approved |
| [003620](requirements/functional/administration/staff/003620_month-sign-off.md) | The approver signs off or returns a month | approved |
| [003621](requirements/functional/administration/staff/003621_month-correction.md) | A closed or signed-off month changes only with a reason | approved |
| [003622](requirements/functional/administration/staff/003622_mails.md) | Each step sends a mail without the content of the absence | approved |
| [003623](requirements/functional/administration/staff/003623_document-assignments.md) | The feature has two assignments for documents | approved |
| [003624](requirements/functional/administration/staff/003624_month-record.md) | The month record lists the days and names two persons | approved |
| [003625](requirements/functional/administration/staff/003625_document-read.md) | A document of the feature opens only by the read rule of the feature | approved |
| [003626](requirements/functional/administration/staff/003626_calendar.md) | The Kalender shows an approved absence only as absent | approved |
| [003627](requirements/functional/administration/staff/003627_no-kind-outside.md) | No other module shows the kind of an absence | approved |
| [003628](requirements/functional/administration/staff/003628_retention.md) | The worker deletes old data after a time limit | approved |
| [003629](requirements/functional/administration/staff/003629_audit.md) | Each change of the feature is in the audit log | approved |
| [003630](requirements/functional/administration/staff/003630_export.md) | The year of an employee is an XLSX file | approved |
| [003631](requirements/functional/administration/staff/003631_mcp.md) | An agent token acts only on the own data | approved |
| [003632](requirements/functional/administration/staff/003632_page.md) | The feature is one page with a calendar of the working time | draft |
| [003633](requirements/functional/administration/staff/003633_ui-texts.md) | Each text of the feature is a UI text in German and English | approved |
| [003634](requirements/functional/administration/staff/003634_privacy.md) | The privacy export holds the staff data, and an erasure waits for the time limit | approved |
| [003635](requirements/functional/administration/staff/003635_account-merge.md) | A merge of accounts moves the employment | approved |
| [003636](requirements/functional/administration/staff/003636_settings-page.md) | The limits and the hint texts of the feature are one settings page of the administration | approved |
| [003637](requirements/functional/administration/staff/003637_month-level.md) | The level Monat shows the sums of each day and the absences as bands | approved |
| [003638](requirements/functional/administration/staff/003638_week-level.md) | The level Woche shows the time entries in an hour grid | approved |
| [003639](requirements/functional/administration/staff/003639_year-level.md) | The level Jahr shows twelve rows of days and opens a month on a press | approved |
| [003640](requirements/functional/administration/staff/003640_day-panel.md) | The panel of Woche and Monat shows the clock, the chosen day and the sums of the month | draft |
| [003641](requirements/functional/administration/staff/003641_year-panel.md) | The panel of Jahr shows the balances and the absences of the year | draft |
| [003642](requirements/functional/administration/staff/003642_close-places.md) | A month closes from the panel of the month and from its row of the year | draft |
| [003643](requirements/functional/administration/staff/003643_person-selection.md) | An approver and a manager choose the employees at the start of the head | draft |
| [003644](requirements/functional/administration/staff/003644_all-employees.md) | The view of all employees shows the persons as rows, the queue and the months | draft |
| [003645](requirements/functional/administration/staff/003645_dialogs.md) | Each form of the page opens as a dialog | draft |
| [003646](requirements/functional/administration/staff/003646_employee-page.md) | The employments are a list page of the administration with a sub page per employment | approved |
| [003647](requirements/functional/administration/staff/003647_address.md) | The address of the page holds the level, the day and the person | draft |
| [003905](requirements/functional/administration/staff/003905_admin-section.md) | The administration has a section Personal with four pages | approved |
| [003906](requirements/functional/administration/staff/003906_absence-kinds-page.md) | The absence kinds are a list page of the administration | approved |
| [003907](requirements/functional/administration/staff/003907_free-days-page.md) | The free days are a list page of the administration | approved |
| [000136](requirements/functional/administration/translations/000136_all-languages-editable.md) | Every i18n text is editable in English too | approved |
| [000336](requirements/functional/administration/translations/000336_catalog-source.md) | The frontend catalog is the source of UI texts | replaced |
| [000337](requirements/functional/administration/translations/000337_language-lifecycle.md) | A new language starts inactive | approved |
| [000338](requirements/functional/administration/translations/000338_extra-language-scope.md) | A text without the extra language falls back to English | approved |
| [003700](requirements/functional/administration/translations/003700_catalog-in-backend.md) | The backend holds the UI texts and serves them | approved |
| [000121](requirements/functional/applications/applications/000121_apply-buttons.md) | The wizard submit button is Antrag anlegen | approved |
| [000122](requirements/functional/applications/applications/000122_on-behalf-capture.md) | An Antrag can be captured on behalf of a person | approved |
| [000123](requirements/functional/applications/applications/000123_received-on.md) | The received date is at most 365 days back | approved |
| [000124](requirements/functional/applications/applications/000124_match-by-email.md) | A guest e-mail of an active account becomes that account | approved |
| [000125](requirements/functional/applications/applications/000125_unconfirmed-guest.md) | An unconfirmed guest Antrag rests | approved |
| [000126](requirements/functional/applications/applications/000126_transition-notes.md) | Transition notes are visible to the applicant | approved |
| [000127](requirements/functional/applications/applications/000127_applicant-view.md) | The applicant sees the team as actor | approved |
| [000128](requirements/functional/applications/applications/000128_timeline-vote-link.md) | The timeline links the deciding vote | approved |
| [000129](requirements/functional/applications/applications/000129_keep-open-after-transition.md) | An Antrag stays open after a transition in Aufgaben | approved |
| [000130](requirements/functional/applications/applications/000130_pii-fields.md) | PII fields need org.application.view | approved |
| [000132](requirements/functional/applications/applications/000132_approval-with-deviation.md) | An approval can deviate | approved |
| [000374](requirements/functional/applications/applications/000374_pinned-validation.md) | Antrag data is checked against its pinned form | approved |
| [000375](requirements/functional/applications/applications/000375_versioned-edit.md) | An edit is versioned and audited without values | approved |
| [000376](requirements/functional/applications/applications/000376_anonymize-all.md) | An anonymization removes every copy of personal data | approved |
| [000377](requirements/functional/applications/applications/000377_state-since.md) | The time in a state is shown | approved |
| [000441](requirements/functional/applications/applications/000441_capture-mail.md) | The applicant gets a mail about a captured Antrag | approved |
| [000442](requirements/functional/applications/applications/000442_capture-detail.md) | The detail names who captured the Antrag | approved |
| [000542](requirements/functional/applications/applications/000542_one-predecessor.md) | An Antrag can have one Vorgänger | removed |
| [000543](requirements/functional/applications/applications/000543_predecessor-picker-scope.md) | The Vorgänger picker lists only readable Anträge | removed |
| [000544](requirements/functional/applications/applications/000544_predecessor-prefill.md) | A Vorgänger chosen at creation prefills the form | removed |
| [000545](requirements/functional/applications/applications/000545_link-later.md) | A Vorgänger linked later adds only the link | removed |
| [000546](requirements/functional/applications/applications/000546_detail-links.md) | The detail shows Vorgänger and Folgeanträge | removed |
| [000588](requirements/functional/applications/applications/000588_my-applications.md) | Meine Anträge lists the Anträge of the address | approved |
| [000751](requirements/functional/applications/applications/000751_observers.md) | An Antrag can have observers | approved |
| [000752](requirements/functional/applications/applications/000752_observer-reads.md) | An observer reads the Antrag and does not change it | approved |
| [000753](requirements/functional/applications/applications/000753_observer-no-pii.md) | An observer does not see personal fields | approved |
| [000754](requirements/functional/applications/applications/000754_observer-mails.md) | An observer gets the status mails | approved |
| [000755](requirements/functional/applications/applications/000755_observer-removal.md) | A removed observer loses the access at once | approved |
| [000880](requirements/functional/applications/applications/000880_pdf-export.md) | An Antrag downloads as PDF | approved |
| [000881](requirements/functional/applications/applications/000881_pdf-content.md) | The Antrag PDF shows the Antrag like the detail page | approved |
| [000882](requirements/functional/applications/applications/000882_pdf-no-pii-without-right.md) | The Antrag PDF shows only what the reader may see | approved |
| [000883](requirements/functional/applications/applications/000883_pdf-name.md) | The Antrag PDF is named after the Antrag | approved |
| [000888](requirements/functional/applications/applications/000888_pdf-signatures.md) | The Antrag PDF of an Antragsart can end with a signature section | approved |
| [001170](requirements/functional/applications/applications/001170_apply-type-in-url.md) | The chosen Antragsart stands in the apply URL | approved |
| [001171](requirements/functional/applications/applications/001171_apply-unknown-type.md) | An apply link to an unknown Antragsart opens the type step | approved |
| [001172](requirements/functional/applications/applications/001172_public-type-key.md) | The public list of Antragstypen gives the key | approved |
| [001173](requirements/functional/applications/applications/001173_apply-old-type-link.md) | An old apply link with the type id still works | approved |
| [001180](requirements/functional/applications/applications/001180_type-groups.md) | Admins group the Antragsarten | approved |
| [001181](requirements/functional/applications/applications/001181_apply-type-groups.md) | Step 1 shows the Antragsarten by group with the group text | approved |
| [001182](requirements/functional/applications/applications/001182_apply-ungrouped-types.md) | Antragsarten without a group stand last under Weitere Anträge | approved |
| [001183](requirements/functional/applications/applications/001183_type-group-order.md) | Admins set the order of the groups and of the Antragsarten | approved |
| [001184](requirements/functional/applications/applications/001184_no-general-apply-text.md) | Step 1 has no general text, only the group texts | approved |
| [001610](requirements/functional/applications/applications/001610_approval-asks-amount.md) | Every approval asks for the approved amount | approved |
| [001611](requirements/functional/applications/applications/001611_vote-stores-amount.md) | A vote that approves stores the approved amount | approved |
| [001612](requirements/functional/applications/applications/001612_both-amounts-shown.md) | List, detail and export show the requested and the approved amount | approved |
| [001613](requirements/functional/applications/applications/001613_backfill-approved-amount.md) | Existing approvals get their approved amount | approved |
| [001620](requirements/functional/applications/applications/001620_amend-approved-amount.md) | An approved Antrag takes a changed approval | approved |
| [001621](requirements/functional/applications/applications/001621_amend-shows-old-and-new.md) | The timeline and the audit show the old and the new approval | approved |
| [001622](requirements/functional/applications/applications/001622_amend-above-requested.md) | A changed approved amount can be higher than the requested amount | approved |
| [001660](requirements/functional/applications/applications/001660_change-application-type.md) | A submitted Antrag can change its Antragsart | approved |
| [001661](requirements/functional/applications/applications/001661_change-type-missing-fields.md) | A change of the Antragsart sends missing required fields to the applicant | approved |
| [001662](requirements/functional/applications/applications/001662_change-type-old-values.md) | Values the new form does not have stay readable | approved |
| [001663](requirements/functional/applications/applications/001663_change-type-timeline.md) | The timeline and the audit show the old and the new Antragsart | approved |
| [001690](requirements/functional/applications/applications/001690_member-comment-internal.md) | A member comment is internal by default | approved |
| [001691](requirements/functional/applications/applications/001691_comment-visibility-labels.md) | The visibility switch names who reads the comment | approved |
| [001692](requirements/functional/applications/applications/001692_comment-visibility-visible.md) | The chosen visibility shows before sending | approved |
| [001700](requirements/functional/applications/applications/001700_list-multi-select.md) | The Antrag list has a multiple selection | approved |
| [001701](requirements/functional/applications/applications/001701_bulk-transition.md) | A bulk status change uses only transitions allowed for each selected Antrag | approved |
| [001702](requirements/functional/applications/applications/001702_bulk-message.md) | A bulk message adds one public comment to each Antrag | approved |
| [001704](requirements/functional/applications/applications/001704_bulk-set-status.md) | The bulk action of the Antrag list sets a status and skips the Anträge that cannot take it | approved |
| [001710](requirements/functional/applications/applications/001710_draft-not-submitted.md) | A draft says that it is not submitted | approved |
| [001711](requirements/functional/applications/applications/001711_draft-reminder-mail.md) | A draft without a change for 7 days gets one reminder mail | approved |
| [001712](requirements/functional/applications/applications/001712_withdraw-confirm.md) | A withdrawal asks first and does not show in a draft | approved |
| [001720](requirements/functional/applications/applications/001720_new-version-button.md) | A closed Antrag offers "Erneut beantragen" | approved |
| [001721](requirements/functional/applications/applications/001721_new-version-link.md) | A new version links to the old Antrag | approved |
| [001722](requirements/functional/applications/applications/001722_new-version-closes-old.md) | Submitting the new version closes the old Antrag | removed |
| [001982](requirements/functional/applications/applications/001982_applications-list-capture-fab.md) | The Anträge list has only the FAB Antrag erfassen | approved |
| [003005](requirements/functional/applications/applications/003005_pdf-signature-rows.md) | The signature rows of the Antrag PDF are a setting of the Antragsart | approved |
| [003009](requirements/functional/applications/applications/003009_signatures-always.md) | The Antrag PDF always ends with the signature rows of its Antragsart | approved |
| [003270](requirements/functional/applications/applications/003270_bulk-one-transaction-per-antrag.md) | A bulk action runs each Antrag in its own transaction | approved |
| [003433](requirements/functional/applications/applications/003433_application-list-row-menu.md) | Each row of the Anträge has the menu of its detail | approved |
| [003450](requirements/functional/applications/applications/003450_type-audience.md) | An Antragsart is public or open to chosen teams | approved |
| [003451](requirements/functional/applications/applications/003451_type-audience-gate.md) | Only the audience of an Antragsart sees it and files it | approved |
| [003452](requirements/functional/applications/applications/003452_type-audience-sign-in.md) | A link to an Antragsart asks a visitor to sign in first | approved |
| [003453](requirements/functional/applications/applications/003453_apply-tab.md) | The navigation has the tab Antrag stellen | approved |
| [003456](requirements/functional/applications/applications/003456_application-type-name.md) | An Antrag carries the name of its Antragsart | approved |
| [003497](requirements/functional/applications/applications/003497_apply-wide-sheet.md) | Antrag stellen is one window high with a wide sheet | approved |
| [000421](requirements/functional/applications/dashboard/000421_dashboard.md) | The start page is a work list with a side sheet | replaced |
| [000550](requirements/functional/applications/dashboard/000550_start-due-cards.md) | Start shows the due cards of the person | replaced |
| [000650](requirements/functional/applications/dashboard/000650_start-apply-button-tab-line.md) | Antrag stellen stands in the tab line of the desktop start page | replaced |
| [000750](requirements/functional/applications/dashboard/000750_start-tab-line-buttons-same-size.md) | The two buttons in the tab line of the start page have the same size | replaced |
| [000227](requirements/functional/applications/flow/000227_one-active-flow.md) | There is one active flow | approved |
| [000228](requirements/functional/applications/flow/000228_state-kinds.md) | A state is normal or a vote state | approved |
| [000229](requirements/functional/applications/flow/000229_guard-whitelist.md) | Guards and actions come from a whitelist | approved |
| [000230](requirements/functional/applications/flow/000230_actor-gates-manual.md) | Actor gates apply only to manual transitions | approved |
| [000231](requirements/functional/applications/flow/000231_compare-fails-closed.md) | A guard on a field fails closed | approved |
| [000232](requirements/functional/applications/flow/000232_optimistic-lock.md) | A transition fires only from the current state | approved |
| [000233](requirements/functional/applications/flow/000233_branch-by-vote-only.md) | Only the vote result fires a vote branch | approved |
| [000234](requirements/functional/applications/flow/000234_no-auto-exit-from-vote.md) | No automatic exit from a vote state | approved |
| [000235](requirements/functional/applications/flow/000235_leave-cancels-votes.md) | Leaving a vote state cancels its votes | approved |
| [000236](requirements/functional/applications/flow/000236_status-event.md) | A status change is recorded | approved |
| [000237](requirements/functional/applications/flow/000237_actions-after-commit.md) | Actions run after the commit and never undo it | approved |
| [000238](requirements/functional/applications/flow/000238_one-dispatcher.md) | Every fire path runs the full action chain | approved |
| [000239](requirements/functional/applications/flow/000239_add-to-meeting.md) | A transition into a vote state can add the Antrag to a meeting | approved |
| [000240](requirements/functional/applications/flow/000240_implicit-mails.md) | Every state change sends the implicit mails | approved |
| [000241](requirements/functional/applications/flow/000241_minute-cron.md) | The minute cron advances and cleans up | approved |
| [000242](requirements/functional/applications/flow/000242_revert-status.md) | A status revert works only from the reverted state | approved |
| [000243](requirements/functional/applications/flow/000243_vote-gremium-snapshot.md) | The vote team is a snapshot | approved |
| [000244](requirements/functional/applications/flow/000244_budget-locked-by-vote.md) | The cost centre is locked during a budget vote | approved |
| [000245](requirements/functional/applications/flow/000245_applicant-transitions.md) | Applicant transitions need actorIsApplicant | approved |
| [000459](requirements/functional/applications/flow/000459_vote-state-branches.md) | A vote state has exactly one pass and one fail branch | approved |
| [000571](requirements/functional/applications/flow/000571_approved-state.md) | A flow state can mark an Antrag as approved or denied | approved |
| [000572](requirements/functional/applications/flow/000572_approved-amount-from-state.md) | The approved amount follows the approved state | approved |
| [001600](requirements/functional/applications/flow/001600_decision-outside-platform.md) | A vote state takes a decision made outside the platform | approved |
| [001601](requirements/functional/applications/flow/001601_outside-decision-cancels-votes.md) | A decision made outside the platform cancels the open votes | approved |
| [001602](requirements/functional/applications/flow/001602_outside-decision-timeline.md) | The timeline shows a decision made outside the platform | approved |
| [001603](requirements/functional/applications/flow/001603_record-decision-permission.md) | Recording a decision made outside the platform needs its own permission | approved |
| [001650](requirements/functional/applications/flow/001650_force-status-reason.md) | A forced status needs a reason from a list | approved |
| [001651](requirements/functional/applications/flow/001651_force-status-report.md) | An admin page lists the forced status changes | approved |
| [001652](requirements/functional/applications/flow/001652_force-status-old-reason.md) | A forced change without a reason counts as Ohne Grund | approved |
| [001653](requirements/functional/applications/flow/001653_force-approval-asks-amount.md) | A forced approval asks for the approved amount | approved |
| [003134](requirements/functional/applications/flow/003134_flow-layout-from-initial-state.md) | The flow layout runs from the initial state to the terminal states | approved |
| [003137](requirements/functional/applications/flow/003137_flow-selection-in-view.md) | A selected item of the flow moves into view | approved |
| [003173](requirements/functional/applications/flow/003173_flow-canvas-bpmn.md) | The flow canvas draws the flow in BPMN notation | approved |
| [003380](requirements/functional/applications/flow/003380_leave-approval-clears-decision.md) | A manual move out of the approved states clears the approval | approved |
| [000133](requirements/functional/applications/forms/000133_positions-shape.md) | A positions answer has label and offers | approved |
| [000134](requirements/functional/applications/forms/000134_offer-limits.md) | Offer counts have limits | approved |
| [000135](requirements/functional/applications/forms/000135_funding-field.md) | The requested funding is separate from the costs | approved |
| [000280](requirements/functional/applications/forms/000280_pin-not-mutate.md) | A form version is never changed | approved |
| [000281](requirements/functional/applications/forms/000281_inactive-type.md) | A type without an active form is closed | approved |
| [000282](requirements/functional/applications/forms/000282_system-title.md) | Every form has a title field | approved |
| [000284](requirements/functional/applications/forms/000284_definition-check.md) | A form definition is checked at save time | approved |
| [000285](requirements/functional/applications/forms/000285_jsonlogic-whitelist.md) | JsonLogic uses a whitelist | approved |
| [000286](requirements/functional/applications/forms/000286_all-errors.md) | Answer validation reports all errors | approved |
| [000287](requirements/functional/applications/forms/000287_pattern-limits.md) | A pattern check cannot hang | approved |
| [000288](requirements/functional/applications/forms/000288_finite-numbers.md) | Numbers are finite decimals | approved |
| [000289](requirements/functional/applications/forms/000289_form-revision.md) | A form change is versioned and audited | approved |
| [000471](requirements/functional/applications/forms/000471_type-retention.md) | Antrag types can keep their own retention | approved |
| [001630](requirements/functional/applications/forms/001630_cost-total-line.md) | The Kostenaufstellung shows the total cost and the requested amount | replaced |
| [001631](requirements/functional/applications/forms/001631_cost-per-person.md) | The cost line shows the amount per person | replaced |
| [001632](requirements/functional/applications/forms/001632_cost-line-in-detail.md) | The Antrag detail shows no cost line | approved |
| [001640](requirements/functional/applications/forms/001640_placeholder-offer-warning.md) | The form warns about a placeholder offer | approved |
| [001641](requirements/functional/applications/forms/001641_placeholder-warning-not-blocking.md) | A placeholder warning does not block the submit | approved |
| [001670](requirements/functional/applications/forms/001670_form-rules.md) | A form version has rules across fields | approved |
| [001671](requirements/functional/applications/forms/001671_form-rules-same-check.md) | Frontend and backend check the same form rules | approved |
| [001680](requirements/functional/applications/forms/001680_cost-centre-field-subtree.md) | A Kostenstelle field can limit its picker to a subtree | approved |
| [001681](requirements/functional/applications/forms/001681_cost-centre-outside-subtree.md) | The server refuses a Kostenstelle outside the subtree | approved |
| [001730](requirements/functional/applications/forms/001730_position-files.md) | A position takes files in the form | removed |
| [001731](requirements/functional/applications/forms/001731_submit-without-file-warning.md) | A submit without a file asks for a confirmation | approved |
| [001732](requirements/functional/applications/forms/001732_type-requires-file.md) | An Antragsart can require a file | approved |
| [002840](requirements/functional/applications/forms/002840_computed-amount.md) | The server computes a computed amount | approved |
| [002841](requirements/functional/applications/forms/002841_computed-amount-cents.md) | A computed amount is a whole number of cents | approved |
| [002842](requirements/functional/applications/forms/002842_computed-amount-display.md) | A computed amount shows as money | approved |
| [002843](requirements/functional/applications/forms/002843_computed-amount-toggle.md) | The form builder makes a computed field the amount | approved |
| [002960](requirements/functional/applications/forms/002960_computed-reads-rule-values.md) | A computed field reads the values of a form rule | approved |
| [002961](requirements/functional/applications/forms/002961_computed-empty-on-failure.md) | A computed field that cannot be computed stays empty | approved |
| [002962](requirements/functional/applications/forms/002962_computed-format.md) | A computed field has a display format | approved |
| [002963](requirements/functional/applications/forms/002963_computed-format-editor.md) | The form builder sets the format of a computed field | approved |
| [002964](requirements/functional/applications/forms/002964_computed-format-display.md) | A computed value shows in its format | approved |
| [002990](requirements/functional/applications/forms/002990_funding-hint-own-help.md) | The funding hint is the help of the field | approved |
| [003000](requirements/functional/applications/forms/003000_cost-line-switch.md) | The cost line is a setting of the positions field | replaced |
| [003001](requirements/functional/applications/forms/003001_placeholder-warning-switch.md) | The placeholder warning is a setting of the positions field | replaced |
| [003002](requirements/functional/applications/forms/003002_position-files-switch.md) | The files per position are a setting of the positions field | removed |
| [003003](requirements/functional/applications/forms/003003_file-reminder-switch.md) | The question about a missing file is a setting of the positions field | replaced |
| [003004](requirements/functional/applications/forms/003004_funding-cap-switch.md) | The cap of the funding at the total cost is a setting | approved |
| [003006](requirements/functional/applications/forms/003006_funding-no-auto-hint.md) | A funding field without help shows no hint | approved |
| [003008](requirements/functional/applications/forms/003008_positions-sum-row.md) | The sum of the positions is a row below the positions | approved |
| [003010](requirements/functional/applications/forms/003010_hints-from-config.md) | Every hint of a form comes from the form config | approved |
| [001270](requirements/functional/collaboration/activity/001270_activity-page.md) | The activity page lists the events of the items of a person | approved |
| [001271](requirements/functional/collaboration/activity/001271_items-of-a-person.md) | An item belongs to a person when they made, hold or touched it | approved |
| [001272](requirements/functional/collaboration/activity/001272_reuse-gates.md) | The activity page reuses the read gate of each module | approved |
| [001273](requirements/functional/collaboration/activity/001273_hide-own-actions.md) | The activity page hides the own actions by default | approved |
| [001274](requirements/functional/collaboration/activity/001274_kind-filter.md) | The activity page filters by the kind of item | approved |
| [001275](requirements/functional/collaboration/activity/001275_new-since-last-visit.md) | New events since the last visit are marked | approved |
| [001276](requirements/functional/collaboration/activity/001276_paging.md) | The activity page loads 50 events per step without a time limit | approved |
| [001300](requirements/functional/collaboration/activity/001300_activity-is-the-start-page.md) | The activity page is the start page | approved |
| [001301](requirements/functional/collaboration/activity/001301_apply-button-in-activity-header.md) | Antrag stellen stands in the header of the activity page | replaced |
| [001302](requirements/functional/collaboration/activity/001302_live-meeting-on-activity.md) | The activity page shows a running meeting above the list | approved |
| [001307](requirements/functional/collaboration/activity/001307_no-system-archive.md) | The automatic archive of a to-do card is not an activity | approved |
| [001010](requirements/functional/collaboration/committees/001010_info-tab.md) | The Info tab is the first tab of a team | approved |
| [001011](requirements/functional/collaboration/committees/001011_info-edit-permission.md) | Only team.info.edit edits the Info of a team | approved |
| [001012](requirements/functional/collaboration/committees/001012_info-links.md) | An Info link has a label and a web address | approved |
| [001013](requirements/functional/collaboration/committees/001013_info-markdown.md) | The Info text is sanitized Markdown | approved |
| [001014](requirements/functional/collaboration/committees/001014_info-save.md) | An Info save is versioned and audited | approved |
| [001015](requirements/functional/collaboration/committees/001015_info-empty.md) | An empty Info tab shows only to its editors | approved |
| [001850](requirements/functional/collaboration/committees/001850_notify-members.md) | A team notifies its members | approved |
| [001851](requirements/functional/collaboration/committees/001851_notify-permission.md) | Only team.member.notify sends a message to the members | approved |
| [001852](requirements/functional/collaboration/committees/001852_notify-recipients.md) | The message goes to each member of the team | approved |
| [001853](requirements/functional/collaboration/committees/001853_notify-template.md) | The members message is a mail template | approved |
| [001854](requirements/functional/collaboration/committees/001854_notify-checks.md) | A members message is checked and audited | approved |
| [002600](requirements/functional/collaboration/committees/002600_manage-opens-gremien-page.md) | Team verwalten opens the own page of the team in the Verwaltung | approved |
| [003078](requirements/functional/collaboration/committees/003078_info-edit-action.md) | The edit action of a filled Info sits under it | approved |
| [003276](requirements/functional/collaboration/committees/003276_attendance-month-without-meeting.md) | A month without a meeting is a narrow column with a dash | approved |
| [003277](requirements/functional/collaboration/committees/003277_attendance-cell-badges.md) | An attendance cell holds its badges | approved |
| [003022](requirements/functional/collaboration/events/003022_event-element.md) | An Event is an element of its own | approved |
| [003023](requirements/functional/collaboration/events/003023_event-fields.md) | An Event holds these fields | approved |
| [003024](requirements/functional/collaboration/events/003024_event-shop.md) | An Event has a link to its shop | approved |
| [003025](requirements/functional/collaboration/events/003025_event-status.md) | An Event has a status of its status list | approved |
| [003026](requirements/functional/collaboration/events/003026_event-rights.md) | The team of an Event gives its rights | approved |
| [003027](requirements/functional/collaboration/events/003027_events-page.md) | Veranstaltungen is a page of its own with a list and a detail | approved |
| [003028](requirements/functional/collaboration/events/003028_events-segments.md) | The page Veranstaltungen has four segments | replaced |
| [003029](requirements/functional/collaboration/events/003029_event-detail.md) | The detail of an Event shows its money, decisions and series | approved |
| [003030](requirements/functional/collaboration/events/003030_event-next-edition.md) | Folgeveranstaltung anlegen copies the plan | approved |
| [003031](requirements/functional/collaboration/events/003031_event-migration.md) | The migration makes an Event of each event card | approved |
| [003032](requirements/functional/collaboration/events/003032_events-feature-switch.md) | Veranstaltungen have a feature switch | approved |
| [003033](requirements/functional/collaboration/events/003033_event-reach.md) | An Event is a link kind, a search source and a calendar entry | approved |
| [003034](requirements/functional/collaboration/events/003034_events-export-webhooks.md) | Veranstaltungen have an export and webhook events | approved |
| [003041](requirements/functional/collaboration/events/003041_event-bookings-collapsed.md) | Many bookings of an Event fold into one row | approved |
| [003042](requirements/functional/collaboration/events/003042_event-status-field.md) | The detail of an Event changes the status in a dropdown | approved |
| [003132](requirements/functional/collaboration/events/003132_event-start-end-pair.md) | The detail of an Event shows the start and the end side by side | approved |
| [003407](requirements/functional/collaboration/events/003407_event-list-row-menu.md) | Each row of the Veranstaltungen has the menu of its detail | approved |
| [003442](requirements/functional/collaboration/events/003442_events-period-chip.md) | The page Veranstaltungen filters by the period | approved |
| [001420](requirements/functional/collaboration/graph/001420_graph-page.md) | The page Graph shows the elements of a person and their relations | approved |
| [001421](requirements/functional/collaboration/graph/001421_graph-permission.md) | The graph needs its own permission | approved |
| [001422](requirements/functional/collaboration/graph/001422_graph-read-rules.md) | The graph shows only what the person reads | approved |
| [001423](requirements/functional/collaboration/graph/001423_graph-nodes.md) | The graph shows the elements that have a relation | approved |
| [001424](requirements/functional/collaboration/graph/001424_graph-relations.md) | The graph shows links and the built-in relations | approved |
| [001431](requirements/functional/collaboration/graph/001431_graph-api.md) | The graph has its own API | approved |
| [001432](requirements/functional/collaboration/graph/001432_graph-features.md) | A kind of a feature that is off does not show in the graph | approved |
| [001434](requirements/functional/collaboration/graph/001434_graph-neighbour-steps.md) | The graph shows the neighbours of the hits up to a count of steps | approved |
| [002790](requirements/functional/collaboration/graph/002790_graph-load-more.md) | "Mehr laden" of the graph stands over the zoom buttons | approved |
| [003271](requirements/functional/collaboration/graph/003271_graph-filter-values.md) | The graph filters have fixed dates and a fresh state | approved |
| [001400](requirements/functional/collaboration/links/001400_any-to-any.md) | Any two elements can link to each other | approved |
| [001401](requirements/functional/collaboration/links/001401_no-direction.md) | A link has no direction | approved |
| [001402](requirements/functional/collaboration/links/001402_one-row-two-ends.md) | A link is one row with two typed ends | approved |
| [001403](requirements/functional/collaboration/links/001403_card-links-move.md) | The card links move to the new table | approved |
| [001404](requirements/functional/collaboration/links/001404_link-rights.md) | A person links what the person reads and writes on one end | approved |
| [001405](requirements/functional/collaboration/links/001405_only-card-grants.md) | Only a card gives read access to its links | approved |
| [001406](requirements/functional/collaboration/links/001406_predecessor-stays.md) | The Vorgänger stays its own relation | removed |
| [001407](requirements/functional/collaboration/links/001407_one-linked-section.md) | Each element shows all its links in Verknüpft | approved |
| [001408](requirements/functional/collaboration/links/001408_one-picker.md) | Verknüpfen searches every kind | approved |
| [001409](requirements/functional/collaboration/links/001409_links-api.md) | The links have their own API | approved |
| [001410](requirements/functional/collaboration/links/001410_cost-centre-needs-budget-write.md) | A cost centre link needs a budget write right | approved |
| [002923](requirements/functional/collaboration/links/002923_link-audit.md) | Each added or removed link has an audit entry | approved |
| [003360](requirements/functional/collaboration/links/003360_document-link-kind.md) | A document is a link kind | approved |
| [003523](requirements/functional/collaboration/links/003523_predecessor-links-become-links.md) | Each stored Vorgänger becomes a link | approved |
| [000151](requirements/functional/collaboration/notifications/000151_task-mail-recipients.md) | Task mails go only to who can act | approved |
| [000152](requirements/functional/collaboration/notifications/000152_team-mails-opt-in.md) | Team mails about Anträge are off by default | approved |
| [000153](requirements/functional/collaboration/notifications/000153_sandboxed-templates.md) | Mail placeholders use camelCase | approved |
| [000306](requirements/functional/collaboration/notifications/000306_mail-queue.md) | Mails go through the queue | approved |
| [000307](requirements/functional/collaboration/notifications/000307_mail-once.md) | A mail is sent once | approved |
| [000308](requirements/functional/collaboration/notifications/000308_mail-link.md) | Every mail links its element | approved |
| [000309](requirements/functional/collaboration/notifications/000309_mail-preferences.md) | A person controls their mail kinds | approved |
| [000310](requirements/functional/collaboration/notifications/000310_mail-languages.md) | Mail texts are in German and English | approved |
| [000312](requirements/functional/collaboration/notifications/000312_task-reminders.md) | Task reminders follow the admin setting | approved |
| [000998](requirements/functional/collaboration/notifications/000998_mail-platform-name.md) | A mail names the platform by its branding name | approved |
| [000999](requirements/functional/collaboration/notifications/000999_mail-logo.md) | The head of a mail shows the logo of the branding | approved |
| [001000](requirements/functional/collaboration/notifications/001000_mail-accent.md) | The button and the links of a mail use the accent colour | approved |
| [001001](requirements/functional/collaboration/notifications/001001_mail-footer-text.md) | The footer of a mail shows the E-Mail-Fußzeile | approved |
| [001002](requirements/functional/collaboration/notifications/001002_mail-footer-copyright.md) | The footer of a mail shows the copyright line | approved |
| [001003](requirements/functional/collaboration/notifications/001003_mail-footer-legal-links.md) | The footer of a mail shows the legal links | approved |
| [001004](requirements/functional/collaboration/notifications/001004_mail-dark-colours.md) | A mail has light and dark colours | approved |
| [002500](requirements/functional/collaboration/notifications/002500_push-per-device.md) | A person switches on push for one device | approved |
| [002501](requirements/functional/collaboration/notifications/002501_push-switch-per-kind.md) | Push has its own switch per kind | approved |
| [002502](requirements/functional/collaboration/notifications/002502_push-urgent-defaults.md) | Only urgent kinds push by default | approved |
| [002503](requirements/functional/collaboration/notifications/002503_push-content.md) | A push shows a title and one short line | approved |
| [002504](requirements/functional/collaboration/notifications/002504_push-feature-switch.md) | Push has a feature switch | approved |
| [002505](requirements/functional/collaboration/notifications/002505_push-vapid-key.md) | The platform makes its own push key | approved |
| [002506](requirements/functional/collaboration/notifications/002506_push-expired-devices.md) | An expired device subscription is removed | approved |
| [002507](requirements/functional/collaboration/notifications/002507_push-accounts-only.md) | Only accounts get push | approved |
| [002508](requirements/functional/collaboration/notifications/002508_push-jump-buttons.md) | A push can carry jump buttons | approved |
| [002509](requirements/functional/collaboration/notifications/002509_push-direct-actions.md) | A push can act without opening the app | approved |
| [002510](requirements/functional/collaboration/notifications/002510_push-endpoint-guard.md) | A push goes only to a known push service | approved |
| [002550](requirements/functional/collaboration/notifications/002550_push-bell-activity.md) | A bell in the head of Aktivität asks for push and opens the settings | approved |
| [000328](requirements/functional/collaboration/search/000328_reuse-gates.md) | Search reuses the gate of each module | approved |
| [000329](requirements/functional/collaboration/search/000329_query-length.md) | Search needs two characters | approved |
| [000330](requirements/functional/collaboration/search/000330_per-kind-cap.md) | Search shows 5 hits per kind | approved |
| [003060](requirements/functional/collaboration/teams/003060_team-entity.md) | A team is a named group of persons | replaced |
| [003061](requirements/functional/collaboration/teams/003061_gremium-inherent-team.md) | Every Gremium has exactly one inherent team | replaced |
| [003062](requirements/functional/collaboration/teams/003062_sub-teams.md) | A team can have sub-teams | replaced |
| [003063](requirements/functional/collaboration/teams/003063_free-team-members.md) | The managers of a team add its members by hand | replaced |
| [003064](requirements/functional/collaboration/teams/003064_sub-team-members-separate.md) | A sub-team does not add its members to the parent team | replaced |
| [003065](requirements/functional/collaboration/teams/003065_create-team.md) | team.create creates a team and a team manager creates a sub-team | replaced |
| [003066](requirements/functional/collaboration/teams/003066_gremium-team-managers.md) | team.manage in a Gremium role manages the inherent team | replaced |
| [003067](requirements/functional/collaboration/teams/003067_team-board.md) | Every team with the feature board has its own board | approved |
| [003068](requirements/functional/collaboration/teams/003068_board-entry-team.md) | A board entry names a team or a person | replaced |
| [003069](requirements/functional/collaboration/teams/003069_termin-invite-team.md) | A Termin invites teams and persons | approved |
| [003070](requirements/functional/collaboration/teams/003070_external-calendar-team.md) | An external calendar belongs to a team | approved |
| [003071](requirements/functional/collaboration/teams/003071_team-person-picker.md) | The picker of a Termin offers teams and persons | approved |
| [003072](requirements/functional/collaboration/teams/003072_teams-tab.md) | The tab Gremien is the tab Teams | replaced |
| [003073](requirements/functional/collaboration/teams/003073_permission-board-kind.md) | The board kind of a permission is called permission | removed |
| [003074](requirements/functional/collaboration/teams/003074_team-api-mcp.md) | Teams have an API and read tools in the MCP | approved |
| [003076](requirements/functional/collaboration/teams/003076_teams-tab-visibility.md) | Every team member sees the tab Teams | replaced |
| [003077](requirements/functional/collaboration/teams/003077_free-team-info.md) | A team with the feature info has an Info tab | approved |
| [003282](requirements/functional/collaboration/teams/003282_platform-board-team.md) | The board Plattform becomes the board of a team | approved |
| [003283](requirements/functional/collaboration/teams/003283_tickets-removed.md) | The platform has no tickets | approved |
| [003418](requirements/functional/collaboration/teams/003418_team-list-row-menu.md) | Each row of the Teams has the menu of its detail | approved |
| [003419](requirements/functional/collaboration/teams/003419_team-meetings-row-menu.md) | Each row of the tab Sitzungen of a team has the menu of its meeting | approved |
| [003705](requirements/functional/collaboration/teams/003705_meeting-settings-routes.md) | The meeting settings of a team and the meeting defaults have their own routes | approved |
| [000150](requirements/functional/collaboration/tickets/000150_public-report.md) | Anyone can report a help ticket | removed |
| [000313](requirements/functional/collaboration/tickets/000313_reporter-view.md) | A reporter account follows its tickets | removed |
| [000314](requirements/functional/collaboration/tickets/000314_team-work.md) | The team works on tickets | replaced |
| [000315](requirements/functional/collaboration/tickets/000315_sender-block.md) | A sender can be blocked | removed |
| [000316](requirements/functional/collaboration/tickets/000316_ticket-retention.md) | Closed tickets are anonymized after the retention time | removed |
| [000317](requirements/functional/collaboration/tickets/000317_context-url.md) | A ticket context keeps only platform pages | removed |
| [002700](requirements/functional/collaboration/tickets/002700_ticket-bereich.md) | Each ticket belongs to one Bereich | removed |
| [002701](requirements/functional/collaboration/tickets/002701_bereich-plattform.md) | The Bereich Plattform takes the reports of the help menu | removed |
| [002702](requirements/functional/collaboration/tickets/002702_bereich-gremium.md) | A Bereich belongs to one Gremium or to no Gremium | removed |
| [002703](requirements/functional/collaboration/tickets/002703_work-right.md) | The work right in a Bereich comes from the Gremium | removed |
| [002704](requirements/functional/collaboration/tickets/002704_assignee-in-bereich.md) | Only a person with the work right in the Bereich is assignee or mentioned | removed |
| [002705](requirements/functional/collaboration/tickets/002705_bereich-settings.md) | The admin page Hilfe & Tickets holds the Bereiche | removed |
| [002706](requirements/functional/collaboration/tickets/002706_kategorien.md) | Each Bereich has its own Kategorien | removed |
| [002707](requirements/functional/collaboration/tickets/002707_move-ticket.md) | A ticket can move to a different Bereich | removed |
| [002708](requirements/functional/collaboration/tickets/002708_status-waiting.md) | A ticket has the status Wartet auf Antwort | removed |
| [002709](requirements/functional/collaboration/tickets/002709_answer-ends-waiting.md) | An answer of the sender ends Wartet auf Antwort | removed |
| [002710](requirements/functional/collaboration/tickets/002710_reopen-window.md) | An answer on a closed ticket opens it again for 14 days | removed |
| [002711](requirements/functional/collaboration/tickets/002711_ticket-source.md) | A ticket names its source | removed |
| [002712](requirements/functional/collaboration/tickets/002712_ticket-by-hand.md) | The team creates a ticket by hand | removed |
| [002713](requirements/functional/collaboration/tickets/002713_bereich-in-app.md) | A Bereich can take tickets from signed-in persons | removed |
| [002714](requirements/functional/collaboration/tickets/002714_random-ticket-number.md) | A new ticket gets a random number of eight characters | removed |
| [002715](requirements/functional/collaboration/tickets/002715_bereich-filter.md) | The ticket list shows the Bereiche of the person | removed |
| [002716](requirements/functional/collaboration/tickets/002716_anonymization-removes-mail-data.md) | The anonymization of a ticket removes its mail data | removed |
| [002717](requirements/functional/collaboration/tickets/002717_new-ticket-mail.md) | A new ticket is mailed to the team of its Bereich | removed |
| [002718](requirements/functional/collaboration/tickets/002718_assigned-mail.md) | The new assignee gets a mail | removed |
| [002719](requirements/functional/collaboration/tickets/002719_existing-tickets.md) | The tickets from before the Bereiche belong to Plattform | removed |
| [000147](requirements/functional/collaboration/todos/000147_board-kinds.md) | Boards per team and per person | approved |
| [000149](requirements/functional/collaboration/todos/000149_no-status-sync.md) | No status sync between ticket and card | removed |
| [000318](requirements/functional/collaboration/todos/000318_board-rights.md) | Board rights depend on the board kind | replaced |
| [000319](requirements/functional/collaboration/todos/000319_unreadable-404.md) | An unreadable board is not found | approved |
| [000320](requirements/functional/collaboration/todos/000320_members-only.md) | Only members are assigned or mentioned | approved |
| [000321](requirements/functional/collaboration/todos/000321_no-transfer-to-personal.md) | A shared card does not move to a personal board | approved |
| [000322](requirements/functional/collaboration/todos/000322_transfer-rules.md) | A transfer keeps what the target supports | approved |
| [000323](requirements/functional/collaboration/todos/000323_done-column.md) | The done column sets the completion time | approved |
| [000324](requirements/functional/collaboration/todos/000324_live-pings.md) | Boards update live | approved |
| [000325](requirements/functional/collaboration/todos/000325_todo-mails.md) | To-do mails go to assignees | approved |
| [000326](requirements/functional/collaboration/todos/000326_card-on-agenda.md) | A card can go on the agenda | approved |
| [000327](requirements/functional/collaboration/todos/000327_link-access.md) | A link shows nothing without access | replaced |
| [000443](requirements/functional/collaboration/todos/000443_board-columns.md) | A board has one done column | approved |
| [000444](requirements/functional/collaboration/todos/000444_boards-tab.md) | The to-do tab is Boards | approved |
| [000467](requirements/functional/collaboration/todos/000467_card-version-conflict.md) | Concurrent card edits give 409 | approved |
| [000478](requirements/functional/collaboration/todos/000478_event-card.md) | An Event is a card with event data | replaced |
| [000479](requirements/functional/collaboration/todos/000479_event-totals.md) | An Event shows the totals of its links | approved |
| [000480](requirements/functional/collaboration/todos/000480_event-picker.md) | A Buchung can name its Event | replaced |
| [000481](requirements/functional/collaboration/todos/000481_one-event-per-element.md) | An Antrag or a Buchung belongs to at most one Event | approved |
| [000482](requirements/functional/collaboration/todos/000482_event-decisions.md) | An Event lists its decisions | approved |
| [000483](requirements/functional/collaboration/todos/000483_event-series.md) | An Event can belong to a series | approved |
| [000484](requirements/functional/collaboration/todos/000484_next-edition.md) | Folgeveranstaltung anlegen copies the plan, not the facts | replaced |
| [000485](requirements/functional/collaboration/todos/000485_events-findable.md) | Archived Events stay findable | replaced |
| [000486](requirements/functional/collaboration/todos/000486_event-calendar.md) | An Event with a start is in the calendar | replaced |
| [000487](requirements/functional/collaboration/todos/000487_card-grants-read.md) | A card gives read access to its links | approved |
| [000488](requirements/functional/collaboration/todos/000488_to-do-becomes-event-once.md) | A to-do becomes an Event only once | replaced |
| [000489](requirements/functional/collaboration/todos/000489_links-are-called-linked.md) | The cards of an element are under Verknüpft | replaced |
| [000547](requirements/functional/collaboration/todos/000547_create-card-from-element.md) | A card is created from the detail of an element | approved |
| [000548](requirements/functional/collaboration/todos/000548_link-card-from-element.md) | An element is linked to a card from its detail | replaced |
| [000549](requirements/functional/collaboration/todos/000549_due-cards-in-calendar.md) | A due card of a person is in their calendar | approved |
| [000551](requirements/functional/collaboration/todos/000551_meeting-gremium-linked.md) | A meeting shows its links and a team its board | approved |
| [000552](requirements/functional/collaboration/todos/000552_cost-centre-link.md) | A card can link a cost centre | approved |
| [000553](requirements/functional/collaboration/todos/000553_card-to-agenda.md) | A card is put on the agenda from the card | approved |
| [000554](requirements/functional/collaboration/todos/000554_duplicate-card.md) | A card can be duplicated | approved |
| [000555](requirements/functional/collaboration/todos/000555_item-to-card.md) | A checklist item becomes a card | approved |
| [000573](requirements/functional/collaboration/todos/000573_card-links-both-ways.md) | A link between two cards shows on both cards | replaced |
| [000735](requirements/functional/collaboration/todos/000735_termin-link.md) | A card can link a Termin | approved |
| [000736](requirements/functional/collaboration/todos/000736_event-times.md) | The start and the end of an Event can have a time | approved |
| [001060](requirements/functional/collaboration/todos/001060_free-boards.md) | A free board belongs to no single team | replaced |
| [001061](requirements/functional/collaboration/todos/001061_free-board-create.md) | Admins and holders of todo.create_board create a free board | replaced |
| [001062](requirements/functional/collaboration/todos/001062_free-board-roles.md) | Each member entry of a free board has a role | replaced |
| [001063](requirements/functional/collaboration/todos/001063_gremium-entry-live.md) | A Gremium entry stands for the members of the Gremium at the time of the read | replaced |
| [001064](requirements/functional/collaboration/todos/001064_free-board-manage.md) | Members with Verwalten and admins manage a free board | replaced |
| [001065](requirements/functional/collaboration/todos/001065_free-board-assignees.md) | Assignees of a free board are its members who edit | replaced |
| [001066](requirements/functional/collaboration/todos/001066_free-board-global-keys.md) | todo.all and todo.read_all reach free boards | replaced |
| [001067](requirements/functional/collaboration/todos/001067_free-boards-in-picker.md) | Free boards show in the board picker after the team boards | replaced |
| [001068](requirements/functional/collaboration/todos/001068_free-board-archive.md) | A manager archives a free board and only an admin deletes it | replaced |
| [001069](requirements/functional/collaboration/todos/001069_free-board-agenda.md) | A card of a free board goes on the agenda of each of its Gremien | replaced |
| [001070](requirements/functional/collaboration/todos/001070_gremium-tab-own-board.md) | The To-Dos tab of a team shows only the board of the team | replaced |
| [001071](requirements/functional/collaboration/todos/001071_free-board-added-mail.md) | A person added to a board by hand gets a mail | approved |
| [001072](requirements/functional/collaboration/todos/001072_gremium-boards-stay.md) | The board of a team stays its own kind | replaced |
| [001073](requirements/functional/collaboration/todos/001073_team-board-stays.md) | The team board Plattform stays a team board | removed |
| [001075](requirements/functional/collaboration/todos/001075_free-board-transfer.md) | A card moves between a free board and other shared boards | replaced |
| [001076](requirements/functional/collaboration/todos/001076_free-board-api.md) | Free boards are created and managed through the API and MCP | replaced |
| [001077](requirements/functional/collaboration/todos/001077_gremium-board-entries.md) | A board of a team takes more teams and persons | replaced |
| [001078](requirements/functional/collaboration/todos/001078_board-rights.md) | Board rights depend on the board kind and its entries | replaced |
| [001096](requirements/functional/collaboration/todos/001096_system-entry-name.md) | A system entry names the short name | approved |
| [003130](requirements/functional/collaboration/todos/003130_team-boards-group.md) | The board picker calls the group of the team boards Teams | approved |
| [003292](requirements/functional/collaboration/todos/003292_readers-are-assignees.md) | Every member of a team who reads its board can be assigned | approved |
| [003293](requirements/functional/collaboration/todos/003293_readers-comment.md) | Every member of a board writes comments | approved |
| [003294](requirements/functional/collaboration/todos/003294_assignee-edits-own-card.md) | An assigned reader works on the own card | approved |
| [003585](requirements/functional/collaboration/todos/003585_free-board-is-team.md) | A free board is a team with only the feature board | approved |
| [003586](requirements/functional/collaboration/todos/003586_new-board-makes-team.md) | The Boards tab has no action that makes a board | approved |
| [003587](requirements/functional/collaboration/todos/003587_board-rights.md) | The to-do permissions of a team give the rights on its board | approved |
| [003588](requirements/functional/collaboration/todos/003588_free-board-migration.md) | The migration makes a team of each free board and roles of its entries | approved |
| [003589](requirements/functional/collaboration/todos/003589_board-picker-groups.md) | The board picker has the groups Persönlich and Teams | approved |
| [003390](requirements/functional/collaboration/web-links/003390_web-link-kind.md) | A web address is a kind of link end | approved |
| [003395](requirements/functional/collaboration/web-links/003395_paste-address.md) | Verknüpfen takes a pasted web address | approved |
| [003396](requirements/functional/collaboration/web-links/003396_web-link-rights.md) | A web link shows to each reader of the other element | approved |
| [003397](requirements/functional/collaboration/web-links/003397_host-removed.md) | A web link whose host is no longer allowed does not show | approved |
| [003398](requirements/functional/collaboration/web-links/003398_not-in-outputs.md) | No output for other readers names a web link | approved |
| [003399](requirements/functional/collaboration/web-links/003399_graph.md) | The graph shows web links | approved |
| [003400](requirements/functional/collaboration/web-links/003400_mcp.md) | An MCP link tool names a web address by its address | approved |
| [000138](requirements/functional/finance/budget/000138_cost-centre-picker.md) | The cost centre pickers are fixed | approved |
| [000139](requirements/functional/finance/budget/000139_close-fiscal-year.md) | A fiscal year closes and reopens | approved |
| [000140](requirements/functional/finance/budget/000140_default-fiscal-year.md) | The default fiscal year holds today | approved |
| [000141](requirements/functional/finance/budget/000141_fiscal-year-delete.md) | A fiscal year in use is not deleted | approved |
| [000142](requirements/functional/finance/budget/000142_duplicate-booking.md) | A booking can be duplicated | approved |
| [000143](requirements/functional/finance/budget/000143_transfer-kind.md) | A transfer is a kind in the Art filter | approved |
| [000144](requirements/functional/finance/budget/000144_cost-centre-items.md) | The cost centre card lists Anträge and bookings | replaced |
| [000145](requirements/functional/finance/budget/000145_revert-keeps-invoice.md) | A reverted booking keeps the invoice status | replaced |
| [000246](requirements/functional/finance/budget/000246_path-key.md) | A cost centre has a stable path key | approved |
| [000247](requirements/functional/finance/budget/000247_roll-up.md) | Allocation flows down, consumption flows up | approved |
| [000248](requirements/functional/finance/budget/000248_available-formula.md) | The available amount can be negative | approved |
| [000249](requirements/functional/finance/budget/000249_state-classes.md) | Flow states classify the amount of an Antrag | replaced |
| [000250](requirements/functional/finance/budget/000250_decision-gremium.md) | The deciding team is inherited | approved |
| [000251](requirements/functional/finance/budget/000251_fiscal-year-bounds.md) | A fiscal year starts on a day from 1 to 28 | approved |
| [000252](requirements/functional/finance/budget/000252_closed-year-refuses.md) | A closed fiscal year refuses money changes | approved |
| [000253](requirements/functional/finance/budget/000253_euro-only.md) | Amounts are euro only | approved |
| [000254](requirements/functional/finance/budget/000254_delete-in-use.md) | A cost centre in use is not deleted | approved |
| [000255](requirements/functional/finance/budget/000255_money-audit.md) | Every money change is audited and revertable | approved |
| [000256](requirements/functional/finance/budget/000256_transfer-pair.md) | A transfer is a pair of bookings | approved |
| [000257](requirements/functional/finance/budget/000257_income-no-application.md) | An income never belongs to an Antrag | approved |
| [000258](requirements/functional/finance/budget/000258_sub-bookings.md) | A booking can have sub-bookings | approved |
| [000259](requirements/functional/finance/budget/000259_gremium-view.md) | Team members see the cost centres of their team | approved |
| [000629](requirements/functional/finance/budget/000629_booking-lowers-bound.md) | A booking lowers the bound amount of its Antrag | approved |
| [000790](requirements/functional/finance/budget/000790_cost-centre-side.md) | A Kostenstelle below the top level has a side | replaced |
| [000791](requirements/functional/finance/budget/000791_budget-plan.md) | A fiscal year has one Haushaltsplan with versions | approved |
| [000792](requirements/functional/finance/budget/000792_plan-version-steps.md) | A plan version passes the steps of its budget | approved |
| [000793](requirements/functional/finance/budget/000793_plan-version-editable.md) | Only a draft version can be edited | approved |
| [000794](requirements/functional/finance/budget/000794_plan-line.md) | A plan line holds the Ansatz of one Kostenstelle | approved |
| [000795](requirements/functional/finance/budget/000795_plan-balanced.md) | A plan version is balanced before the decision | approved |
| [000796](requirements/functional/finance/budget/000796_one-version-in-force.md) | One version of a plan is in force | approved |
| [000797](requirements/functional/finance/budget/000797_allocation-from-plan.md) | The plan in force sets the allocations | approved |
| [000798](requirements/functional/finance/budget/000798_allocation-locked-by-plan.md) | A year with a plan in force refuses a direct allocation change | approved |
| [000799](requirements/functional/finance/budget/000799_nachtrag-from-in-force.md) | A Nachtrag starts as a copy of the version in force | approved |
| [000800](requirements/functional/finance/budget/000800_plan-permission.md) | A plan write needs org.finance.budget.configure | approved |
| [000801](requirements/functional/finance/budget/000801_plan-closed-year.md) | A closed fiscal year refuses plan changes | approved |
| [000802](requirements/functional/finance/budget/000802_plan-audit.md) | Each plan state change is audited | approved |
| [000803](requirements/functional/finance/budget/000803_plan-switch-creates-stammplan.md) | A new fiscal year of a Haushalt with the plan switch gets its draft at once | approved |
| [000804](requirements/functional/finance/budget/000804_budget-tab-views.md) | The Haushalt tab has the views Bewirtschaftung and Planung | approved |
| [000805](requirements/functional/finance/budget/000805_planning-list.md) | The list of Planung shows the plan as a tree | approved |
| [000806](requirements/functional/finance/budget/000806_plan-page-steps.md) | The plan page shows the steps of the version | approved |
| [000807](requirements/functional/finance/budget/000807_plan-page-sums.md) | The plan page shows the sums and the balance | approved |
| [000808](requirements/functional/finance/budget/000808_plan-page-tables.md) | The plan page lists income and expenses in two tables | approved |
| [000809](requirements/functional/finance/budget/000809_plan-page-nachtrag-columns.md) | A Nachtrag is shown beside the version in force | approved |
| [000810](requirements/functional/finance/budget/000810_draft-edit-in-table.md) | A draft is edited in the table | approved |
| [000811](requirements/functional/finance/budget/000811_plan-submit-needs-balance.md) | An unbalanced draft cannot go to the vote | approved |
| [000812](requirements/functional/finance/budget/000812_draft-field-saves-on-leave.md) | An amount field of a draft saves when the person leaves it | approved |
| [000814](requirements/functional/finance/budget/000814_plan-switch.md) | A top-level Kostenstelle has a plan switch | approved |
| [000815](requirements/functional/finance/budget/000815_planning-detail.md) | The detail of Planung shows the plan or one line | approved |
| [000816](requirements/functional/finance/budget/000816_plan-line-marks.md) | A plan line of an expense holds the Vermerke | approved |
| [000817](requirements/functional/finance/budget/000817_cost-centre-side-set.md) | The side is set on a direct child of the top level | replaced |
| [000818](requirements/functional/finance/budget/000818_plan-line-is-membership.md) | A plan line makes a Kostenstelle part of the year | approved |
| [000819](requirements/functional/finance/budget/000819_plan-line-remove.md) | A draft version can lose a line | approved |
| [000820](requirements/functional/finance/budget/000820_cost-centre-in-plan-no-delete.md) | A Kostenstelle of a decided plan cannot be deleted | approved |
| [000821](requirements/functional/finance/budget/000821_plan-line-snapshot.md) | A decided version keeps the name and the key of each line | approved |
| [000822](requirements/functional/finance/budget/000822_year-shows-plan-members.md) | A year with a plan shows only its Kostenstellen | approved |
| [000823](requirements/functional/finance/budget/000823_plan-steps-per-budget.md) | A budget holds the steps of its Haushaltsplan | approved |
| [000824](requirements/functional/finance/budget/000824_plan-version-keeps-steps.md) | A version keeps the steps it started with | approved |
| [000825](requirements/functional/finance/budget/000825_plan-step-recorded.md) | A person records a passed step | approved |
| [000826](requirements/functional/finance/budget/000826_plan-step-by-vote.md) | An accepted vote of the Gremium passes its step | replaced |
| [000827](requirements/functional/finance/budget/000827_plan-steps-edit.md) | The steps of a budget are edited in its edit form | approved |
| [000828](requirements/functional/finance/budget/000828_admin-lists-budgets.md) | Verwaltung lists only the budgets | approved |
| [000829](requirements/functional/finance/budget/000829_cost-centre-create-in-budget-tab.md) | A Kostenstelle is created in the Haushalt tab | approved |
| [000830](requirements/functional/finance/budget/000830_cost-centre-create-in-draft.md) | A Kostenstelle created in a draft gets a line | approved |
| [000831](requirements/functional/finance/budget/000831_cost-centre-edit-in-budget-tab.md) | A Kostenstelle is edited in the Haushalt tab | approved |
| [000832](requirements/functional/finance/budget/000832_cost-centre-delete-in-budget-tab.md) | A Kostenstelle is deleted in the Haushalt tab | approved |
| [000833](requirements/functional/finance/budget/000833_allocation-set-in-budget-tab.md) | The allocation of a year without a plan in force is set in the Haushalt tab | approved |
| [000834](requirements/functional/finance/budget/000834_inactive-cost-centre-hidden.md) | An inactive Kostenstelle is hidden in the Haushalt tab | approved |
| [000835](requirements/functional/finance/budget/000835_plan-version-delete.md) | A draft version can be deleted | approved |
| [000836](requirements/functional/finance/budget/000836_fiscal-year-delete-with-plan.md) | A fiscal year with a decided plan cannot be deleted | approved |
| [000837](requirements/functional/finance/budget/000837_plan-copy-from-year.md) | A new plan can copy the plan of another year | approved |
| [000838](requirements/functional/finance/budget/000838_plan-step-vote.md) | The vote of a plan step runs in a meeting of its team | approved |
| [000839](requirements/functional/finance/budget/000839_plan-back-to-draft-ends-votes.md) | A version back in draft ends the votes of its steps | approved |
| [000840](requirements/functional/finance/budget/000840_plan-page-confirmations.md) | The plan page asks before an action that binds or deletes | approved |
| [000841](requirements/functional/finance/budget/000841_plan-step-named.md) | A request that records a step names the step | approved |
| [000842](requirements/functional/finance/budget/000842_plan-write-lock.md) | A write in the tree of a budget takes the lock of the budget | approved |
| [000844](requirements/functional/finance/budget/000844_gremium-with-budget-not-deleted.md) | A team with a budget is not deleted | approved |
| [000845](requirements/functional/finance/budget/000845_fiscal-year-only-through-its-budget.md) | A fiscal year changes only through its own budget | approved |
| [000846](requirements/functional/finance/budget/000846_allocation-two-decimal-places.md) | An allocation by hand has at most two decimal places | approved |
| [000848](requirements/functional/finance/budget/000848_plan-page-other-budget.md) | Another budget takes the budget before off the plan page | approved |
| [000849](requirements/functional/finance/budget/000849_cost-centre-settings-save-order.md) | The settings of a Kostenstelle save one change after the other | approved |
| [000850](requirements/functional/finance/budget/000850_cost-centre-text-saved-on-close.md) | A typed text of a Kostenstelle is saved when its section goes off the page | approved |
| [000851](requirements/functional/finance/budget/000851_tree-read-order.md) | A budget page drops the answer of an older tree read | approved |
| [000852](requirements/functional/finance/budget/000852_budget-law-terms.md) | The budget pages use the words Haushalt, Titel, Ansatz and Haushaltsplan | approved |
| [000853](requirements/functional/finance/budget/000853_plan-line-side.md) | The side of a Titel is a part of its plan line | approved |
| [000854](requirements/functional/finance/budget/000854_plan-starts-as-draft.md) | A Haushaltsplan starts as a draft | approved |
| [000855](requirements/functional/finance/budget/000855_plan-state-by-hand.md) | A person with an own permission sets the state of a plan by hand | approved |
| [000874](requirements/functional/finance/budget/000874_plan-coverable-default.md) | A budget says if its new plan lines start deckungsfähig | approved |
| [000875](requirements/functional/finance/budget/000875_plan-export.md) | A version of a Haushaltsplan exports as XLSX and as PDF | approved |
| [000876](requirements/functional/finance/budget/000876_plan-in-protocol.md) | A plan on the agenda is an Anlage of the protocol | approved |
| [000877](requirements/functional/finance/budget/000877_rename-in-draft.md) | A Kostenstelle of a Haushalt with a plan gets a new key or name in a draft | approved |
| [000878](requirements/functional/finance/budget/000878_path-key-one-hyphen.md) | The path key of a Kostenstelle has one hyphen | approved |
| [000879](requirements/functional/finance/budget/000879_budget-year-before-cost-centre.md) | A person chooses Haushalt and Haushaltsjahr before the Kostenstelle | approved |
| [000889](requirements/functional/finance/budget/000889_year-before-needs-plan.md) | The columns of the year before show only when that year has a plan | approved |
| [000890](requirements/functional/finance/budget/000890_deciding-gremium-reads-haushalt.md) | A team that decides a plan reads the Haushalt | approved |
| [000927](requirements/functional/finance/budget/000927_gremium-delete-takes-tree-lock.md) | The delete of a team takes the lock of each tree that names it | approved |
| [000928](requirements/functional/finance/budget/000928_plan-readable-question.md) | A page asks whether the reader reads a plan and gets no 403 | approved |
| [000929](requirements/functional/finance/budget/000929_plan-line-with-bookings-stays.md) | The line of a Kostenstelle with bookings is not removed | approved |
| [000930](requirements/functional/finance/budget/000930_fiscal-year-audit.md) | The create and the change of a fiscal year are in the audit log | approved |
| [000964](requirements/functional/finance/budget/000964_plan-pdf-head-line.md) | The head line of the plan PDF sits tight between the title and the table | approved |
| [000968](requirements/functional/finance/budget/000968_plan-pdf-parent-lines-grey.md) | The plan PDF prints a line with lines below it in grey | approved |
| [000990](requirements/functional/finance/budget/000990_late-booking-in-past-year.md) | A past fiscal year that is not closed takes a booking with a date in the year | approved |
| [000991](requirements/functional/finance/budget/000991_close-names-open-antraege.md) | The close of a fiscal year names what stays open, and an Antrag can leave a closed year | approved |
| [000992](requirements/functional/finance/budget/000992_stichtag-keeps-closed-years.md) | A new Stichtag moves only the fiscal years that are not closed | approved |
| [001021](requirements/functional/finance/budget/001021_plan-change-needs-comparison.md) | A plan shows the Änderung only against an Ansatz | approved |
| [001030](requirements/functional/finance/budget/001030_antrag-takes-expense-cost-centre.md) | An Antrag takes only a Kostenstelle on the expense side | approved |
| [001031](requirements/functional/finance/budget/001031_antrag-takes-leaf-cost-centre.md) | An Antrag takes only a Kostenstelle without a Kostenstelle below it | approved |
| [001032](requirements/functional/finance/budget/001032_booking-takes-leaf-cost-centre.md) | A booking takes only a Kostenstelle without a Kostenstelle below it | approved |
| [001033](requirements/functional/finance/budget/001033_antrag-without-money-takes-no-cost-centre.md) | An Antrag of a type without money takes no Kostenstelle | approved |
| [001040](requirements/functional/finance/budget/001040_plan-line-predecessor.md) | A plan line can name its predecessor in the year before | approved |
| [001041](requirements/functional/finance/budget/001041_plan-row-sums-rows-below.md) | A row without its own figure of the year before sums the rows below it | approved |
| [001042](requirements/functional/finance/budget/001042_plan-line-year-before-by-hand.md) | A plan line can set the Ansatz and the Ist of the year before by hand | approved |
| [001130](requirements/functional/finance/budget/001130_plan-lines-as-tree.md) | The lines of a plan show as a tree | approved |
| [001260](requirements/functional/finance/budget/001260_income-titel-figures.md) | An income Titel shows Ansatz, Ist and the deviation | approved |
| [001261](requirements/functional/finance/budget/001261_income-titel-refund.md) | An expense booking on an income Titel is a Rückzahlung | approved |
| [001262](requirements/functional/finance/budget/001262_income-titel-not-available.md) | The Ist of an income Titel does not raise the Verfügbar of the Haushalt | approved |
| [001263](requirements/functional/finance/budget/001263_income-titel-tree-row.md) | The tree row of an income Titel shows its Ansatz and the reached part | approved |
| [001264](requirements/functional/finance/budget/001264_income-titel-section.md) | Income nodes are listed under "Einnahmen" | approved |
| [001872](requirements/functional/finance/budget/001872_view-bookings-filtered.md) | Buchungen ansehen opens the bookings of the cost centre and the year | approved |
| [001873](requirements/functional/finance/budget/001873_cost-centre-items-two-links.md) | The cost centre card lists Anträge and bookings and links to both lists | approved |
| [001874](requirements/functional/finance/budget/001874_bookings-fiscal-year-filter.md) | The bookings list filters by Haushaltsjahr | approved |
| [003011](requirements/functional/finance/budget/003011_internal-cost-centre.md) | A Kostenstelle can be marked Intern, and the Kostenstellen below it are Intern too | approved |
| [003012](requirements/functional/finance/budget/003012_internal-cost-centre-not-in-form.md) | The form does not offer an internal Kostenstelle | approved |
| [003016](requirements/functional/finance/budget/003016_finance-export-permission.md) | The export of finance data needs org.finance.export | approved |
| [003287](requirements/functional/finance/budget/003287_stored-cost-centre-year.md) | A stored cost centre follows its successor in a new fiscal year | approved |
| [003385](requirements/functional/finance/budget/003385_income-titel-booking-card.md) | The Kostenstelle card of a booking shows only the Ist of an income Titel | approved |
| [003386](requirements/functional/finance/budget/003386_income-titel-picker-amount.md) | The Kostenstelle picker shows the Ist of an income Titel | approved |
| [003387](requirements/functional/finance/budget/003387_income-titel-transfer-after.md) | The transfer form shows the Ist after the transfer for an income Titel | approved |
| [003432](requirements/functional/finance/budget/003432_finance-list-row-menu.md) | Each row of the Buchungen and Rechnungen has the menu of its detail | approved |
| [000260](requirements/functional/finance/invoices/000260_invoice-bookings.md) | An invoice is a document with many bookings | approved |
| [000261](requirements/functional/finance/invoices/000261_paid-by-user.md) | Only a user sets an invoice to paid | replaced |
| [000263](requirements/functional/finance/invoices/000263_zugferd-import.md) | A ZUGFeRD invoice fills the form | approved |
| [001290](requirements/functional/finance/invoices/001290_booking-pays-invoice.md) | A new booking sets its invoice to paid | approved |
| [001291](requirements/functional/finance/invoices/001291_revert-reopens-invoice.md) | The revert of a booking sets the invoice it paid back to open | approved |
| [001292](requirements/functional/finance/invoices/001292_invoice-menu-books.md) | The head menu of an invoice has "Buchung anlegen" | approved |
| [003015](requirements/functional/finance/invoices/003015_invoice-permission.md) | The write of an invoice needs invoice.manage or budget.book | replaced |
| [003021](requirements/functional/finance/invoices/003021_month-groups-sort-key.md) | A row without the date of its list goes to its own group, not to its entry month | approved |
| [003582](requirements/functional/finance/invoices/003582_invoice-manage-only.md) | The write of an invoice needs org.finance.invoice.manage | approved |
| [002850](requirements/functional/finance/orders/002850_order-belongs-to-antrag.md) | A Bestellung belongs to at most one Antrag | approved |
| [002851](requirements/functional/finance/orders/002851_order-fields.md) | A Bestellung holds these fields | approved |
| [002852](requirements/functional/finance/orders/002852_order-kind.md) | A Bestellung is an order or an Auslage | approved |
| [002853](requirements/functional/finance/orders/002853_order-status.md) | A Bestellung has a status of its status list | approved |
| [002855](requirements/functional/finance/orders/002855_order-number.md) | A new Bestellung gets a random number of eight characters | approved |
| [002856](requirements/functional/finance/orders/002856_order-url.md) | The link of a Bestellung is an http or https address | approved |
| [002857](requirements/functional/finance/orders/002857_order-moves-no-money.md) | A Bestellung moves no money | approved |
| [002858](requirements/functional/finance/orders/002858_order-needs-approved-antrag.md) | A Bestellung of an Antrag needs an approved Antrag of a type with money | approved |
| [002860](requirements/functional/finance/orders/002860_order-positions.md) | A Bestellung can name positions of the Kostenaufstellung | approved |
| [002861](requirements/functional/finance/orders/002861_order-planned-amount-prefill.md) | The form fills the planned price and the link from the preferred offers | approved |
| [002862](requirements/functional/finance/orders/002862_order-permission.md) | The write of a Bestellung needs org.finance.order.manage | approved |
| [002863](requirements/functional/finance/orders/002863_order-read.md) | A person who reads the Haushalt or the Antrag reads the Bestellungen | approved |
| [002864](requirements/functional/finance/orders/002864_order-applicant-view.md) | The applicant reads the Bezeichnung and the status only | approved |
| [002865](requirements/functional/finance/orders/002865_order-audit.md) | Each write of a Bestellung has an audit entry | approved |
| [002866](requirements/functional/finance/orders/002866_order-timeline.md) | The timeline of the Antrag shows the Bestellungen | approved |
| [002867](requirements/functional/finance/orders/002867_order-version.md) | A change of a Bestellung names its version | approved |
| [002868](requirements/functional/finance/orders/002868_order-sum-warning.md) | A sum above the approved amount warns and does not block | approved |
| [002869](requirements/functional/finance/orders/002869_order-section.md) | The Antrag lists its Bestellungen under Verknüpft | approved |
| [002870](requirements/functional/finance/orders/002870_order-row-menu.md) | The detail of a Bestellung has its actions | approved |
| [002871](requirements/functional/finance/orders/002871_order-attachments.md) | A Bestellung has its own attachments | approved |
| [002872](requirements/functional/finance/orders/002872_order-api.md) | The Bestellungen have their own API | approved |
| [002873](requirements/functional/finance/orders/002873_order-invoice.md) | A Bestellung has at most one invoice | approved |
| [002874](requirements/functional/finance/orders/002874_order-actual-amount-from-invoice.md) | The invoice fills an empty real price | approved |
| [002876](requirements/functional/finance/orders/002876_order-create-invoice.md) | Rechnung anlegen opens the invoice form from the Bestellung | approved |
| [002877](requirements/functional/finance/orders/002877_order-invoice-shows-orders.md) | The invoice detail lists its Bestellungen | approved |
| [002878](requirements/functional/finance/orders/002878_order-booking-reference.md) | A booking can name a Bestellung | approved |
| [002879](requirements/functional/finance/orders/002879_order-create-booking.md) | Buchung anlegen fills the booking form from the Bestellung | approved |
| [002880](requirements/functional/finance/orders/002880_order-marks.md) | A Bestellung shows marks for its invoice and its bookings | approved |
| [002881](requirements/functional/finance/orders/002881_order-cancel-with-booking.md) | The cancel of a booked Bestellung asks first | approved |
| [002883](requirements/functional/finance/orders/002883_orders-list-page.md) | Bestellungen is a page of its own with a list and a detail | approved |
| [002884](requirements/functional/finance/orders/002884_orders-list-segments.md) | The segments of the page Bestellungen follow the kinds of the statuses | replaced |
| [002885](requirements/functional/finance/orders/002885_orders-list-filters.md) | The page Bestellungen filters like the bookings list | approved |
| [002886](requirements/functional/finance/orders/002886_orders-export.md) | The list of Bestellungen exports as XLSX | approved |
| [002887](requirements/functional/finance/orders/002887_order-link-kind.md) | A Bestellung is a link kind | approved |
| [002889](requirements/functional/finance/orders/002889_order-builtin-relations.md) | The relations of a Bestellung show without a link | approved |
| [002890](requirements/functional/finance/orders/002890_order-search-source.md) | The global search finds Bestellungen | approved |
| [002891](requirements/functional/finance/orders/002891_order-webhook-events.md) | The create and the status change of a Bestellung are webhook events | approved |
| [002892](requirements/functional/finance/orders/002892_order-privacy.md) | The buyer of a Bestellung follows the privacy rules | approved |
| [002930](requirements/functional/finance/orders/002930_order-created-by-hand.md) | Only a person creates a Bestellung | approved |
| [002931](requirements/functional/finance/orders/002931_order-offers-antrag-transition.md) | A status change of a Bestellung offers a transition of the Antrag | approved |
| [002932](requirements/functional/finance/orders/002932_position-id.md) | Each position of a Kostenaufstellung has a fixed id | approved |
| [002934](requirements/functional/finance/orders/002934_orders-list-without-order.md) | The list shows the approved Anträge without a Bestellung | removed |
| [002935](requirements/functional/finance/orders/002935_order-shows-antrag-comments.md) | The detail of a Bestellung shows the comments of its Antrag | approved |
| [002936](requirements/functional/finance/orders/002936_order-detail-pane.md) | The detail of a Bestellung shows all of it in one pane | approved |
| [002937](requirements/functional/finance/orders/002937_order-form-in-pane.md) | The form of a Bestellung opens in the pane of the page | approved |
| [003013](requirements/functional/finance/orders/003013_orders-feature-switch.md) | Bestellungen have a feature switch | approved |
| [003014](requirements/functional/finance/orders/003014_order-without-antrag.md) | A Bestellung can have no Antrag | approved |
| [003406](requirements/functional/finance/orders/003406_order-list-row-menu.md) | Each row of the Bestellungen has the menu of its detail | approved |
| [003415](requirements/functional/finance/orders/003415_order-planned-amount-from-approval.md) | A new Bestellung starts with the rest of the approved amount as planned price | approved |
| [003416](requirements/functional/finance/orders/003416_order-title-from-antrag.md) | A new Bestellung starts with the title of its Antrag as Bezeichnung | approved |
| [003441](requirements/functional/finance/orders/003441_orders-booking-chip.md) | The page Bestellungen filters by the booking state | approved |
| [003299](requirements/functional/integrations/documents/003299_service-env.md) | The document service and the signing key come from the environment | approved |
| [003300](requirements/functional/integrations/documents/003300_feature-switch.md) | Documents have a feature switch | approved |
| [003301](requirements/functional/integrations/documents/003301_public-key.md) | The platform publishes the public key of its documents | approved |
| [003302](requirements/functional/integrations/documents/003302_document-element.md) | A document is an element with a number | approved |
| [003303](requirements/functional/integrations/documents/003303_from.md) | A document of an element names its element | approved |
| [003304](requirements/functional/integrations/documents/003304_rights.md) | Who can read a document | approved |
| [003305](requirements/functional/integrations/documents/003305_catalog.md) | The platform reads the document types from the catalog of the service | removed |
| [003306](requirements/functional/integrations/documents/003306_generate.md) | The platform makes a signed PDF through the service | approved |
| [003307](requirements/functional/integrations/documents/003307_upload.md) | An upload is read and becomes a version of its document | approved |
| [003308](requirements/functional/integrations/documents/003308_upload-new.md) | An upload without a document becomes a new document | removed |
| [003309](requirements/functional/integrations/documents/003309_versions.md) | Each PDF of a document is a version | approved |
| [003310](requirements/functional/integrations/documents/003310_admin-mapping.md) | The admin page maps the fields of a document type to the data of the platform | removed |
| [003311](requirements/functional/integrations/documents/003311_form-mapping.md) | An Antragsart has an assignment for its documents | approved |
| [003312](requirements/functional/integrations/documents/003312_mapping-expression.md) | A mapping reads a field with a JsonLogic expression | removed |
| [003313](requirements/functional/integrations/documents/003313_tab.md) | The tab Dokumente lists the documents that a person sees | approved |
| [003314](requirements/functional/integrations/documents/003314_audit.md) | Each change of a document is in the audit log | approved |
| [003315](requirements/functional/integrations/documents/003315_existing-pdfs.md) | Each PDF of the platform comes from the document service | approved |
| [003316](requirements/functional/integrations/documents/003316_service-outside-stack.md) | The document service runs outside the stack of the platform | approved |
| [003317](requirements/functional/integrations/documents/003317_protocol-plan-link-kinds.md) | A protocol and a Haushaltsplan are link kinds | approved |
| [003320](requirements/functional/integrations/documents/003320_list-search.md) | The tab Dokumente searches its documents | approved |
| [003324](requirements/functional/integrations/documents/003324_document-title.md) | The title of a document names its element or its form | approved |
| [003325](requirements/functional/integrations/documents/003325_correspondent.md) | The correspondent of a document is the team of its element | approved |
| [003326](requirements/functional/integrations/documents/003326_change-rights.md) | Who can change a document | approved |
| [003327](requirements/functional/integrations/documents/003327_failed-render.md) | A failed render stores nothing | approved |
| [003328](requirements/functional/integrations/documents/003328_metadata.md) | Each PDF of the platform names its type, its revision and its document as metadata | approved |
| [003329](requirements/functional/integrations/documents/003329_shorten-correspondent.md) | The platform shortens the correspondent for the symbol | approved |
| [003330](requirements/functional/integrations/documents/003330_upload-refused.md) | The platform refuses an upload that it cannot match | approved |
| [003331](requirements/functional/integrations/documents/003331_upload-signature-invalid.md) | The platform refuses an upload with a wrong signature | approved |
| [003332](requirements/functional/integrations/documents/003332_upload-fields.md) | The form fields of an upload are stored and shown | approved |
| [003333](requirements/functional/integrations/documents/003333_equal-content.md) | A render with equal content adds no version | approved |
| [003334](requirements/functional/integrations/documents/003334_form-data-stored.md) | Only a version of a document form stores its data | approved |
| [003335](requirements/functional/integrations/documents/003335_element-action.md) | A document of an element is made by an action on the element | approved |
| [003336](requirements/functional/integrations/documents/003336_one-per-variant.md) | An element has one document for each variant | approved |
| [003337](requirements/functional/integrations/documents/003337_views-not-stored.md) | A PDF that is no document is not stored | approved |
| [003338](requirements/functional/integrations/documents/003338_admin-forms.md) | The page /admin/documents holds the document forms | approved |
| [003339](requirements/functional/integrations/documents/003339_form-id-edition-title.md) | A document form has an ID, an edition and a title | approved |
| [003340](requirements/functional/integrations/documents/003340_form-sections.md) | A document form has the sections and values of the form language | approved |
| [003341](requirements/functional/integrations/documents/003341_form-signatures.md) | A document form has signature fields | approved |
| [003342](requirements/functional/integrations/documents/003342_form-change-keeps-documents.md) | A change of a document form does not change a document | approved |
| [003343](requirements/functional/integrations/documents/003343_make-from-form.md) | The tab Dokumente makes a document from a document form | approved |
| [003344](requirements/functional/integrations/documents/003344_typed-values.md) | A typed value becomes a value of the form language | approved |
| [003345](requirements/functional/integrations/documents/003345_detail.md) | The detail of a document shows its PDF, its facts and its versions | approved |
| [003346](requirements/functional/integrations/documents/003346_antrag-content.md) | The document of an Antrag is built from its form | approved |
| [003347](requirements/functional/integrations/documents/003347_limited-view-pdf.md) | A reader with a limited view gets an Antrag PDF without the hidden answers | approved |
| [003348](requirements/functional/integrations/documents/003348_protocol-assignment.md) | The protocol has one assignment for the platform | approved |
| [003349](requirements/functional/integrations/documents/003349_protocol-first-page.md) | The first page of a protocol shows configured facts of the Sitzung | approved |
| [003350](requirements/functional/integrations/documents/003350_protocol-signatures.md) | The signature fields of a protocol are configured | approved |
| [003351](requirements/functional/integrations/documents/003351_protocol-minutes.md) | The platform writes a protocol as a dataset of the format minutes | approved |
| [003352](requirements/functional/integrations/documents/003352_protocol-two-documents.md) | A protocol has an internal and a public document | approved |
| [003353](requirements/functional/integrations/documents/003353_protocol-public-content.md) | The public document of a protocol holds no name and no marked text | approved |
| [003354](requirements/functional/integrations/documents/003354_plan-assignment.md) | The Haushaltsplan has an assignment for its documents | approved |
| [003355](requirements/functional/integrations/documents/003355_plan-content.md) | The document of a Haushaltsplan is built from the plan | approved |
| [003356](requirements/functional/integrations/documents/003356_not-configured-503.md) | A PDF action answers 503 without the document service | approved |
| [003357](requirements/functional/integrations/documents/003357_protocol-render-fails.md) | A protocol stays a draft when its render fails | approved |
| [003359](requirements/functional/integrations/documents/003359_delete-form-document.md) | A person with org.document.manage deletes a document without an element | approved |
| [003361](requirements/functional/integrations/documents/003361_rerender-migration.md) | A migration marks the documents of elements for a new render | approved |
| [003362](requirements/functional/integrations/documents/003362_rerender-worker.md) | The worker renders each marked document again | approved |
| [003363](requirements/functional/integrations/documents/003363_text-catalog-labels.md) | The fixed labels of a document come from the text catalog | approved |
| [003364](requirements/functional/integrations/documents/003364_element-delete.md) | The delete of an element deletes its documents | approved |
| [003365](requirements/functional/integrations/documents/003365_empty-print.md) | The tab Dokumente prints a document form for filling by hand | approved |
| [003366](requirements/functional/integrations/documents/003366_empty-form-upload.md) | An upload of an empty form becomes a new document | approved |
| [003368](requirements/functional/integrations/documents/003368_type-uuid.md) | Each document type of the platform has a UUID that does not change | approved |
| [003369](requirements/functional/integrations/documents/003369_type-revisions.md) | Each saved change of a document type makes a revision | approved |
| [003370](requirements/functional/integrations/documents/003370_edition-text.md) | The edition of a document type is a text of its revision | approved |
| [003371](requirements/functional/integrations/documents/003371_revision-config-revision.md) | A revision of a document type is a config revision | approved |
| [003372](requirements/functional/integrations/documents/003372_deleted-type-kept.md) | The platform keeps a deleted document type and its revisions | approved |
| [003373](requirements/functional/integrations/documents/003373_version-revision.md) | Each version of a document names its revision | approved |
| [003382](requirements/functional/integrations/documents/003382_image-upload.md) | An upload of images becomes one PDF | approved |
| [003383](requirements/functional/integrations/documents/003383_one-printed-copy.md) | An upload shows one printed copy | approved |
| [003384](requirements/functional/integrations/documents/003384_scan-examination.md) | The platform examines the handwriting of a scan with the dataset of its printed copy | approved |
| [003388](requirements/functional/integrations/documents/003388_scan-fields.md) | The detail of a scan shows each field with handwriting | approved |
| [003389](requirements/functional/integrations/documents/003389_incomplete-scan.md) | The platform refuses a scan that does not show each page of its printed copy | approved |
| [003402](requirements/functional/integrations/documents/003402_download-several.md) | Several documents download as one ZIP file | approved |
| [003404](requirements/functional/integrations/documents/003404_row-menu.md) | Each row of the Dokumente has a menu with Herunterladen and Löschen | approved |
| [003420](requirements/functional/integrations/documents/003420_type-title-beside-id.md) | The title of a document type shows beside its ID | approved |
| [003422](requirements/functional/integrations/documents/003422_dialog-checks-values.md) | The dialog of a document form checks each value against the form language | approved |
| [003423](requirements/functional/integrations/documents/003423_value-format.md) | A text value of a document form can have a format | approved |
| [003424](requirements/functional/integrations/documents/003424_required-row.md) | A row of a document form can be required | approved |
| [003425](requirements/functional/integrations/documents/003425_element-value-kind.md) | A document form has the value kind element | approved |
| [003426](requirements/functional/integrations/documents/003426_element-search.md) | The dialog searches the elements that the person may read | approved |
| [003427](requirements/functional/integrations/documents/003427_element-in-data.md) | A chosen element becomes its number and title with a link to it | approved |
| [003428](requirements/functional/integrations/documents/003428_element-link.md) | A document links each element that its form names | approved |
| [003443](requirements/functional/integrations/documents/003443_signed-shows-algorithm.md) | The state signed shows the name of the algorithm | replaced |
| [003444](requirements/functional/integrations/documents/003444_print-fab-viewer.md) | The print for filling by hand is a FAB and opens in the file viewer | approved |
| [003474](requirements/functional/integrations/documents/003474_version-signer-key.md) | A version stores the public key of its signer | approved |
| [003475](requirements/functional/integrations/documents/003475_signature-key-label.md) | A signature shows the first 8 characters of its key | approved |
| [003476](requirements/functional/integrations/documents/003476_check-file.md) | The platform checks a file without storing it | approved |
| [003477](requirements/functional/integrations/documents/003477_same-bytes-upload.md) | An upload with the bytes of an existing version adds no version | approved |
| [003478](requirements/functional/integrations/documents/003478_unverified-signer.md) | The check shows the name of an unknown key as not verified | approved |
| [003479](requirements/functional/integrations/documents/003479_check-dialog.md) | An upload opens the check of its file in a dialog first | approved |
| [000176](requirements/functional/integrations/external/000176_optional.md) | Integrations are optional | approved |
| [000177](requirements/functional/integrations/external/000177_preview-access.md) | A link preview uses the access of the viewer | approved |
| [000174](requirements/functional/integrations/mcp/000174_acts-as-user.md) | The MCP server acts as the logged-in user | approved |
| [000272](requirements/functional/integrations/mcp/000272_token-scope.md) | An agent token has a scope and a lifetime | approved |
| [000273](requirements/functional/integrations/mcp/000273_forbidden-permissions.md) | An agent never casts a ballot or merges accounts | replaced |
| [000274](requirements/functional/integrations/mcp/000274_revoke-grants.md) | Tokens can be revoked | approved |
| [000385](requirements/functional/integrations/mcp/000385_version-bump.md) | The MCP version moves with its tools | replaced |
| [000386](requirements/functional/integrations/mcp/000386_no-ballot-tool.md) | The MCP has no ballot tool | approved |
| [000387](requirements/functional/integrations/mcp/000387_idp-roles-read-only.md) | Memberships and roles are read-only in the MCP | replaced |
| [000462](requirements/functional/integrations/mcp/000462_forbidden-permissions.md) | No agent token gets a human-only permission | approved |
| [001200](requirements/functional/integrations/mcp/001200_mcp-parity.md) | The MCP server has a tool for every app function | approved |
| [001201](requirements/functional/integrations/mcp/001201_mcp-exclusions.md) | The MCP leaves out a closed list of functions | approved |
| [001232](requirements/functional/integrations/mcp/001232_mcp-name.md) | The MCP server presents itself as workflow | approved |
| [002920](requirements/functional/integrations/mcp/002920_paperless-scope.md) | The scope paperless:use carries only org.integration.paperless.use | approved |
| [002921](requirements/functional/integrations/mcp/002921_no-paperless-copy-by-token.md) | A token does not copy documents into or out of Paperless | approved |
| [002922](requirements/functional/integrations/mcp/002922_paperless-link-end-by-number.md) | An MCP link tool names a Paperless end by its document number | approved |
| [003102](requirements/functional/integrations/mcp/003102_pretix-mollie-read-only.md) | A token reads the pretix and Mollie sums only through the Event | approved |
| [003263](requirements/functional/integrations/mcp/003263_nextcloud-scope.md) | The scope nextcloud:use reaches Nextcloud links | approved |
| [003431](requirements/functional/integrations/mcp/003431_admin-scope-features.md) | The scope admin:write holds org.admin.feature.manage | approved |
| [003590](requirements/functional/integrations/mcp/003590_oauth-scopes-new-keys.md) | The OAuth scopes carry the keys of the new catalogue | approved |
| [003595](requirements/functional/integrations/mcp/003595_scope-teams-write.md) | The OAuth scope of the team rights has the name teams:write | approved |
| [003092](requirements/functional/integrations/mollie/003092_connection-page.md) | An admin connects one Mollie account | approved |
| [003093](requirements/functional/integrations/mollie/003093_feature-switch.md) | Mollie has a feature switch | approved |
| [003094](requirements/functional/integrations/mollie/003094_read-payments.md) | The worker reads the Mollie payments | approved |
| [003095](requirements/functional/integrations/mollie/003095_assign-to-event.md) | A Mollie payment belongs to the Event of its pretix shop | approved |
| [003096](requirements/functional/integrations/mollie/003096_money-in-detail.md) | The detail of an Event shows the Mollie money | approved |
| [003097](requirements/functional/integrations/mollie/003097_book-fees.md) | The Mollie fees are one booking per settlement | approved |
| [003098](requirements/functional/integrations/mollie/003098_only-money.md) | The platform keeps only the money data of Mollie | approved |
| [003099](requirements/functional/integrations/mollie/003099_no-change-in-mollie.md) | The platform changes nothing in Mollie | approved |
| [003103](requirements/functional/integrations/mollie/003103_book-unassigned.md) | A Mollie payment without an Event is booked without a link | approved |
| [003104](requirements/functional/integrations/mollie/003104_manual-refresh.md) | The pages Buchungen and Veranstaltungen fetch the pretix and Mollie data on demand | approved |
| [003241](requirements/functional/integrations/mollie/003241_only-euro.md) | The pretix and Mollie bookings take only amounts in euro | approved |
| [003242](requirements/functional/integrations/mollie/003242_event-chargebacks.md) | A chargeback of a payment of an Event is booked once, through pretix | approved |
| [003250](requirements/functional/integrations/mollie/003250_live-mode-only.md) | The platform reads only live Mollie payments | approved |
| [003251](requirements/functional/integrations/mollie/003251_cost-centres-need-booking-right.md) | The cost centres of the page Mollie need org.finance.booking.manage | approved |
| [003253](requirements/functional/integrations/nextcloud/003253_feature-switch.md) | Nextcloud has a feature switch | approved |
| [003254](requirements/functional/integrations/nextcloud/003254_link-account.md) | A person links a Nextcloud account with OAuth2 | approved |
| [003255](requirements/functional/integrations/nextcloud/003255_tokens-stay-on-server.md) | The Nextcloud tokens of a person stay on the server | approved |
| [003256](requirements/functional/integrations/nextcloud/003256_link-kind.md) | A Nextcloud file is a kind of link end | approved |
| [003257](requirements/functional/integrations/nextcloud/003257_access-per-viewer.md) | Each person sees a Nextcloud file only with the own access | approved |
| [003258](requirements/functional/integrations/nextcloud/003258_link-rights.md) | A person adds a Nextcloud link only with access to the file | approved |
| [003259](requirements/functional/integrations/nextcloud/003259_link-search.md) | The link search finds files in the own Nextcloud | approved |
| [003260](requirements/functional/integrations/nextcloud/003260_open-in-nextcloud.md) | A Nextcloud file opens in Nextcloud | approved |
| [003261](requirements/functional/integrations/nextcloud/003261_not-in-outputs.md) | No output for other readers names a Nextcloud file | approved |
| [003264](requirements/functional/integrations/nextcloud/003264_graph.md) | The graph shows a Nextcloud file only to a reader with access | approved |
| [002511](requirements/functional/integrations/paperless/002511_connection-page.md) | An admin connects one Paperless instance | approved |
| [002512](requirements/functional/integrations/paperless/002512_switch.md) | The insert from Paperless has its own switch | approved |
| [002513](requirements/functional/integrations/paperless/002513_service-account.md) | Each call to Paperless uses the token of the connection | approved |
| [002516](requirements/functional/integrations/paperless/002516_file-final-protocol.md) | A final protocol is filed in Paperless | removed |
| [002517](requirements/functional/integrations/paperless/002517_file-decided-antrag.md) | The PDF of an Antrag is filed at each decision | removed |
| [002518](requirements/functional/integrations/paperless/002518_file-plan-in-force.md) | A Haushaltsplan is filed when it comes into force | removed |
| [002519](requirements/functional/integrations/paperless/002519_document-data.md) | A filed document carries title, type, correspondent, Gremium, number and link | removed |
| [002520](requirements/functional/integrations/paperless/002520_filed-once.md) | A version or an attachment is filed only once | removed |
| [002521](requirements/functional/integrations/paperless/002521_new-version.md) | A new current version becomes a new Paperless document | removed |
| [002522](requirements/functional/integrations/paperless/002522_no-delete.md) | The platform only reads from Paperless, except the marks of the scan import | approved |
| [002523](requirements/functional/integrations/paperless/002523_filing-in-worker.md) | Filing runs in the worker and never blocks an action | removed |
| [002524](requirements/functional/integrations/paperless/002524_permission-use.md) | One permission gives the use of Paperless | approved |
| [002525](requirements/functional/integrations/paperless/002525_open-in-paperless.md) | An element or a document with a filed document links to Paperless | removed |
| [002526](requirements/functional/integrations/paperless/002526_failed-filings.md) | The admin page lists the filings that failed | removed |
| [002527](requirements/functional/integrations/paperless/002527_insert-slash-command.md) | The command Paperless opens the Paperless search in a protocol text | approved |
| [002528](requirements/functional/integrations/paperless/002528_insert-copies.md) | An insert from Paperless copies the document as an embedded PDF | approved |
| [002529](requirements/functional/integrations/paperless/002529_search-outage.md) | The Paperless search tells an outage and keeps the editor | approved |
| [002530](requirements/functional/integrations/paperless/002530_backfill.md) | An admin can file the final documents that exist | removed |
| [002531](requirements/functional/integrations/paperless/002531_audit.md) | Each insert and each change of the connection has an audit entry | approved |
| [002534](requirements/functional/integrations/paperless/002534_search-like-global-search.md) | The Paperless search looks like the global search | approved |
| [002535](requirements/functional/integrations/paperless/002535_file-antrag-attachments.md) | The attachments of an Antrag are filed with its PDF | removed |
| [002762](requirements/functional/integrations/paperless/002762_feature-switch.md) | Paperless has a feature switch | approved |
| [002763](requirements/functional/integrations/paperless/002763_link-kind.md) | A Paperless document is a kind of link end | approved |
| [002764](requirements/functional/integrations/paperless/002764_link-permission.md) | A Paperless link needs the Paperless permission | approved |
| [002765](requirements/functional/integrations/paperless/002765_link-title-stored.md) | A Paperless link keeps the title from the moment of the link | approved |
| [002766](requirements/functional/integrations/paperless/002766_link-search.md) | The link search finds Paperless documents | approved |
| [002767](requirements/functional/integrations/paperless/002767_link-switch.md) | The links to Paperless have their own switch | removed |
| [002768](requirements/functional/integrations/paperless/002768_link-graph.md) | The graph shows linked Paperless documents | approved |
| [002813](requirements/functional/integrations/paperless/002813_address-change-needs-token.md) | A change of the Paperless address needs the token again | approved |
| [002844](requirements/functional/integrations/paperless/002844_links-name-public-address.md) | A link to Paperless names the address for links | approved |
| [003110](requirements/functional/integrations/paperless/003110_file-antrag-at-end-state.md) | The PDF of an Antrag is filed when the Antrag reaches an end state | removed |
| [003111](requirements/functional/integrations/paperless/003111_no-second-upload.md) | An uploaded file is never uploaded again by a new try | removed |
| [003374](requirements/functional/integrations/paperless/003374_file-documents-without-element.md) | A document without an element is filed in Paperless | removed |
| [003375](requirements/functional/integrations/paperless/003375_file-current-version.md) | A filing of an element files the current version of its document | removed |
| [003376](requirements/functional/integrations/paperless/003376_no-filing-of-rerender.md) | A version of the rerender job is not filed | removed |
| [003377](requirements/functional/integrations/paperless/003377_delete-names-paperless.md) | The delete of a document names its Paperless documents | removed |
| [003378](requirements/functional/integrations/paperless/003378_existing-filings-version-one.md) | An existing filing belongs to the first version of its document | removed |
| [003460](requirements/functional/integrations/paperless/003460_import-switch.md) | The scan import has its own switch | approved |
| [003461](requirements/functional/integrations/paperless/003461_import-tags.md) | An admin picks the three tags of the import | approved |
| [003462](requirements/functional/integrations/paperless/003462_import-interval-batch.md) | An admin sets the interval and the batch size of the import | approved |
| [003463](requirements/functional/integrations/paperless/003463_import-scans.md) | The platform imports the scans that carry the import tag | approved |
| [003464](requirements/functional/integrations/paperless/003464_import-marks.md) | The platform marks each processed scan in Paperless | approved |
| [003465](requirements/functional/integrations/paperless/003465_import-retry.md) | An outage is retried at most five times | approved |
| [003466](requirements/functional/integrations/paperless/003466_import-write-right.md) | A run stops when the account cannot write the marks | approved |
| [003467](requirements/functional/integrations/paperless/003467_import-record.md) | The platform records each processed Paperless document | approved |
| [003468](requirements/functional/integrations/paperless/003468_import-same-file.md) | A scan with the bytes of an existing version adds no version | approved |
| [003469](requirements/functional/integrations/paperless/003469_import-reference.md) | An imported version names its Paperless document | approved |
| [003470](requirements/functional/integrations/paperless/003470_import-origin.md) | An imported version has the origin paperless | approved |
| [003471](requirements/functional/integrations/paperless/003471_import-actor.md) | The import acts as the system and writes the audit log | approved |
| [003472](requirements/functional/integrations/paperless/003472_import-malware.md) | A scan with a finding is refused | approved |
| [003473](requirements/functional/integrations/paperless/003473_import-status.md) | The admin page shows the state of the import | approved |
| [003080](requirements/functional/integrations/pretix/003080_connection-page.md) | An admin connects one pretix organizer | approved |
| [003081](requirements/functional/integrations/pretix/003081_feature-switch.md) | Pretix has a feature switch | approved |
| [003082](requirements/functional/integrations/pretix/003082_part-switches.md) | Each part of the pretix integration has its own switch | approved |
| [003083](requirements/functional/integrations/pretix/003083_event-link.md) | An Event links one pretix event or one date of a series | approved |
| [003084](requirements/functional/integrations/pretix/003084_sales-in-detail.md) | The detail of an Event shows the pretix sales | approved |
| [003085](requirements/functional/integrations/pretix/003085_refresh-in-worker.md) | The worker reads the pretix sales | approved |
| [003086](requirements/functional/integrations/pretix/003086_book-orders.md) | Each paid pretix order is booked automatically | approved |
| [003088](requirements/functional/integrations/pretix/003088_no-personal-data.md) | The platform keeps no personal data of pretix orders | approved |
| [003089](requirements/functional/integrations/pretix/003089_no-change-in-pretix.md) | The platform changes nothing in pretix | approved |
| [003090](requirements/functional/integrations/pretix/003090_audit.md) | The pretix actions write audit entries | approved |
| [003091](requirements/functional/integrations/pretix/003091_permission-use.md) | One permission gives the link to pretix | approved |
| [003240](requirements/functional/integrations/pretix/003240_no-test-orders.md) | The platform ignores the test orders of pretix | approved |
| [003243](requirements/functional/integrations/pretix/003243_booking-texts.md) | An admin sets the texts of the pretix and Mollie bookings | approved |
| [003296](requirements/functional/integrations/pretix/003296_split-by-dates.md) | An order of several dates is split by the prices of its positions | approved |
| [002720](requirements/functional/integrations/ticket-mail/002720_postfach-per-bereich.md) | A Bereich has at most one Postfach | removed |
| [002721](requirements/functional/integrations/ticket-mail/002721_postfach-page.md) | An admin sets the Postfach on the admin page | removed |
| [002722](requirements/functional/integrations/ticket-mail/002722_postfach-switch.md) | Each Postfach has a switch | removed |
| [002723](requirements/functional/integrations/ticket-mail/002723_fetch-in-worker.md) | The worker fetches the mails each minute | removed |
| [002724](requirements/functional/integrations/ticket-mail/002724_mail-imported-once.md) | A mail is imported one time | removed |
| [002725](requirements/functional/integrations/ticket-mail/002725_mail-becomes-ticket.md) | A new mail becomes a ticket | removed |
| [002726](requirements/functional/integrations/ticket-mail/002726_thread-by-headers.md) | An answer joins its ticket through the mail headers | removed |
| [002727](requirements/functional/integrations/ticket-mail/002727_thread-by-number.md) | The number in the subject joins only a mail of a participant | removed |
| [002728](requirements/functional/integrations/ticket-mail/002728_mail-as-text.md) | A mail shows as text only | removed |
| [002729](requirements/functional/integrations/ticket-mail/002729_mail-source-kept.md) | The platform keeps the source of each mail | removed |
| [002730](requirements/functional/integrations/ticket-mail/002730_mail-attachments.md) | The attachments of a mail become files of the message | removed |
| [002731](requirements/functional/integrations/ticket-mail/002731_mail-stays-in-postfach.md) | An imported mail moves to a folder and is never deleted | removed |
| [002732](requirements/functional/integrations/ticket-mail/002732_automatic-mails.md) | An automatic mail opens no ticket | removed |
| [002733](requirements/functional/integrations/ticket-mail/002733_answer-as-mail.md) | A public message on a mail ticket goes out as a mail | removed |
| [002734](requirements/functional/integrations/ticket-mail/002734_answer-headers.md) | A sent mail carries the thread headers and the number | removed |
| [002735](requirements/functional/integrations/ticket-mail/002735_answer-recipients.md) | An answer goes to the sender and to the Cc addresses of the thread | removed |
| [002736](requirements/functional/integrations/ticket-mail/002736_answer-sender.md) | A sent mail comes from the address of the Postfach | removed |
| [002737](requirements/functional/integrations/ticket-mail/002737_send-in-worker.md) | The worker sends a mail and shows a failure on the message | removed |
| [002738](requirements/functional/integrations/ticket-mail/002738_confirmation-mail.md) | A new mail ticket gets a confirmation | removed |
| [002739](requirements/functional/integrations/ticket-mail/002739_mail-sender-is-address.md) | The sender of a mail ticket is the address, not an account | removed |
| [002740](requirements/functional/integrations/ticket-mail/002740_blocked-mail-sender.md) | The mail of a blocked sender becomes no ticket | removed |
| [002741](requirements/functional/integrations/ticket-mail/002741_mail-rate-limit.md) | One address opens at most 20 tickets an hour by mail | removed |
| [002742](requirements/functional/integrations/ticket-mail/002742_file-to-paperless.md) | The team files an attachment of a ticket in Paperless | removed |
| [002743](requirements/functional/integrations/ticket-mail/002743_postfach-audit.md) | A change of a Postfach is in the audit log | removed |
| [002812](requirements/functional/integrations/ticket-mail/002812_account-change-needs-password.md) | A change of a mail account needs its password again | removed |
| [002814](requirements/functional/integrations/ticket-mail/002814_confirmation-names-number.md) | The confirmation names only the number of the ticket | removed |
| [002815](requirements/functional/integrations/ticket-mail/002815_confirmation-cap.md) | A Postfach sends at most 30 confirmations an hour | removed |
| [002816](requirements/functional/integrations/ticket-mail/002816_unchecked-sender-marked.md) | A mail message of an unchecked sender is marked | removed |
| [000298](requirements/functional/integrations/webhooks/000298_retry.md) | A failed delivery is retried with backoff | approved |
| [000299](requirements/functional/integrations/webhooks/000299_idempotent-delivery.md) | A delivery runs once per key | approved |
| [000402](requirements/functional/integrations/webhooks/000402_flow-action-only.md) | A webhook fires only through a flow action | replaced |
| [000403](requirements/functional/integrations/webhooks/000403_delete-webhook.md) | A webhook can be deleted | approved |
| [002410](requirements/functional/integrations/webhooks/002410_event-subscriptions.md) | A webhook subscribes to events | approved |
| [002411](requirements/functional/integrations/webhooks/002411_event-catalog.md) | The webhook events come from a fixed catalog | approved |
| [002412](requirements/functional/integrations/webhooks/002412_payload-fields.md) | A webhook chooses the payload fields per event | approved |
| [002413](requirements/functional/integrations/webhooks/002413_personal-fields.md) | A personal payload field is marked and off by default | approved |
| [002414](requirements/functional/integrations/webhooks/002414_filters.md) | A webhook filters by team, Antragsart and target status | approved |
| [002415](requirements/functional/integrations/webhooks/002415_payload-preview.md) | The webhook dialog shows a payload preview | approved |
| [002416](requirements/functional/integrations/webhooks/002416_test-delivery.md) | A webhook can send a test delivery | approved |
| [002417](requirements/functional/integrations/webhooks/002417_payload-at-event-time.md) | The payload is built when the event occurs | approved |
| [002749](requirements/functional/integrations/webhooks/002749_ticket-event-bereich.md) | The ticket event names the Bereich and follows the Gremium filter | removed |
| [002750](requirements/functional/integrations/webhooks/002750_ticket-message-event.md) | A message of the sender is a webhook event | removed |
| [002751](requirements/functional/integrations/webhooks/002751_ticket-status-event.md) | A status change of a ticket is a webhook event | removed |
| [000331](requirements/functional/meetings/calendar/000331_feed.md) | Each person has a calendar feed | approved |
| [000332](requirements/functional/meetings/calendar/000332_feed-404.md) | A wrong feed token is not found | approved |
| [000333](requirements/functional/meetings/calendar/000333_event-defaults.md) | A calendar event has a reminder | approved |
| [000710](requirements/functional/meetings/calendar/000710_calendar-tab.md) | The Kalender is its own tab | approved |
| [000711](requirements/functional/meetings/calendar/000711_calendar-sources.md) | The Kalender shows six kinds of entries | approved |
| [000712](requirements/functional/meetings/calendar/000712_calendar-due-cards.md) | The Kalender shows every readable card with a due date | approved |
| [000713](requirements/functional/meetings/calendar/000713_calendar-filters.md) | The Kalender filters by kind and by team | approved |
| [000714](requirements/functional/meetings/calendar/000714_calendar-entry-opens.md) | An entry opens its own element | approved |
| [000715](requirements/functional/meetings/calendar/000715_termin.md) | A Termin has a title and a time span | approved |
| [000716](requirements/functional/meetings/calendar/000716_termin-create.md) | Each signed-in person creates a Termin | approved |
| [000717](requirements/functional/meetings/calendar/000717_termin-invitations.md) | A Termin invites Gremien and persons | replaced |
| [000718](requirements/functional/meetings/calendar/000718_termin-visibility.md) | Only the creator and the invited persons read a Termin | approved |
| [000719](requirements/functional/meetings/calendar/000719_termin-answers.md) | An invited person answers a Termin | approved |
| [000720](requirements/functional/meetings/calendar/000720_termin-mails.md) | An invited person gets a mail | approved |
| [000721](requirements/functional/meetings/calendar/000721_external-calendars.md) | An admin subscribes an external calendar | approved |
| [000722](requirements/functional/meetings/calendar/000722_external-fetch.md) | The worker fetches external calendars | approved |
| [000723](requirements/functional/meetings/calendar/000723_external-entries.md) | External entries are plain and read-only | approved |
| [000724](requirements/functional/meetings/calendar/000724_feed-termine-external.md) | The personal feed holds Termine and external entries | approved |
| [000725](requirements/functional/meetings/calendar/000725_termin-privacy.md) | Termine are part of the privacy export and erasure | approved |
| [000727](requirements/functional/meetings/calendar/000727_calendar-search.md) | The Kalender search jumps to the hit | approved |
| [000729](requirements/functional/meetings/calendar/000729_external-calendars-admin-page.md) | The admin page Kalender lists and edits the external calendars | approved |
| [000730](requirements/functional/meetings/calendar/000730_public-termin.md) | A Termin can be public | approved |
| [000731](requirements/functional/meetings/calendar/000731_public-calendar-page.md) | The public calendar page shows the public entries | approved |
| [000732](requirements/functional/meetings/calendar/000732_public-meetings.md) | The public calendar shows the meetings of teams with public protocols | approved |
| [000733](requirements/functional/meetings/calendar/000733_public-ics-feed.md) | The public calendar has an ICS feed without a token | approved |
| [000734](requirements/functional/meetings/calendar/000734_public-calendar-noindex.md) | The public calendar is not indexed | approved |
| [000737](requirements/functional/meetings/calendar/000737_event-as-termin.md) | The Kalender shows an Event like a Termin | replaced |
| [000738](requirements/functional/meetings/calendar/000738_termin-invite-person-search.md) | The invitation search finds each active account by name | approved |
| [000740](requirements/functional/meetings/calendar/000740_termin-open-answers.md) | The answer list of a Termin names the invited persons without an answer | approved |
| [000973](requirements/functional/meetings/calendar/000973_rule-with-day-times.md) | A recurrence rule with times of the day gives only the first date | approved |
| [000974](requirements/functional/meetings/calendar/000974_feed-read-time-limit.md) | The read of an external feed has a time limit | approved |
| [001094](requirements/functional/meetings/calendar/001094_feed-name.md) | A calendar feed is named by the short name | approved |
| [000110](requirements/functional/meetings/delegations/000110_per-gremium.md) | Vote delegation is a team setting | approved |
| [000111](requirements/functional/meetings/delegations/000111_delegation-blocks-presence.md) | A member with an active delegation is not present | approved |
| [000112](requirements/functional/meetings/delegations/000112_one-pool.md) | The substitute pool is the only substitute rule | replaced |
| [000113](requirements/functional/meetings/delegations/000113_pool-seats.md) | A pool substitute takes a free seat | approved |
| [000114](requirements/functional/meetings/delegations/000114_pool-read-scope.md) | Pool substitutes read like members | replaced |
| [000362](requirements/functional/meetings/delegations/000362_meeting-bound.md) | A delegation belongs to one meeting | approved |
| [000363](requirements/functional/meetings/delegations/000363_moves-vote.md) | A delegation moves the vote | approved |
| [000364](requirements/functional/meetings/delegations/000364_eligible-delegator.md) | Only a voting member delegates | approved |
| [000365](requirements/functional/meetings/delegations/000365_no-chains.md) | Delegations do not chain | approved |
| [000366](requirements/functional/meetings/delegations/000366_deadline.md) | A delegation has a deadline | approved |
| [000367](requirements/functional/meetings/delegations/000367_roster-privacy.md) | Roster names are visible only to the team | approved |
| [000420](requirements/functional/meetings/delegations/000420_lead-enters-substitute.md) | The lead can enter a pool substitute | approved |
| [000445](requirements/functional/meetings/delegations/000445_pool-seat-cap.md) | Pool seats never exceed the member seats | approved |
| [000446](requirements/functional/meetings/delegations/000446_pool-seat-free.md) | The member frees the pool seat | approved |
| [000447](requirements/functional/meetings/delegations/000447_pool-seat-live.md) | Pool seats need only a live meeting | replaced |
| [000461](requirements/functional/meetings/delegations/000461_external-delegates.md) | External delegates need a team switch | approved |
| [000909](requirements/functional/meetings/delegations/000909_delegate-limit.md) | A delegate holds a limited number of delegations | approved |
| [000910](requirements/functional/meetings/delegations/000910_no-delegation-in-election.md) | An election takes no delegation ballot | approved |
| [000938](requirements/functional/meetings/delegations/000938_pool-substitute-votes-in-election.md) | A pool substitute votes in an election | approved |
| [002692](requirements/functional/meetings/delegations/002692_substitutes-page-per-gremium.md) | The Stellvertretungen of a Gremium have their own page | replaced |
| [002900](requirements/functional/meetings/delegations/002900_delegation-carries-the-vote.md) | A delegation always transfers the voting right | approved |
| [002901](requirements/functional/meetings/delegations/002901_planned-delegations-get-the-vote.md) | Delegations of planned meetings get the voting right | approved |
| [003150](requirements/functional/meetings/delegations/003150_delegates-in-attendance-list.md) | The attendance list of a meeting shows the delegates | approved |
| [003151](requirements/functional/meetings/delegations/003151_present-delegate-counts.md) | A present delegate counts as present | approved |
| [003152](requirements/functional/meetings/delegations/003152_delegate-present-by-seat-or-ballot.md) | A pool seat or a ballot marks a delegate present | approved |
| [003579](requirements/functional/meetings/delegations/003579_offices-read-delegations.md) | org.admin.office.assign reads and revokes each delegation | approved |
| [000092](requirements/functional/meetings/meetings/000092_open-window.md) | A meeting opens in a configured window | approved |
| [000093](requirements/functional/meetings/meetings/000093_state-order.md) | Meeting states move only forward | approved |
| [000094](requirements/functional/meetings/meetings/000094_close-with-open-vote.md) | A meeting with an open vote does not close | approved |
| [000095](requirements/functional/meetings/meetings/000095_prepare-before-open.md) | The protocol and votes can be prepared before the open | approved |
| [000096](requirements/functional/meetings/meetings/000096_no-prep-page.md) | There is no preparation page | approved |
| [000097](requirements/functional/meetings/meetings/000097_delete-removes-votes.md) | A meeting delete removes its votes | approved |
| [000098](requirements/functional/meetings/meetings/000098_agenda-changes.md) | Agenda changes only while planned or live | approved |
| [000099](requirements/functional/meetings/meetings/000099_top-text-editable.md) | A TOP text is editable until the protocol is final | approved |
| [000102](requirements/functional/meetings/meetings/000102_top-attachments-internal.md) | TOP attachments are internal | approved |
| [000103](requirements/functional/meetings/meetings/000103_attendance.md) | Lead-set attendance wins | approved |
| [000104](requirements/functional/meetings/meetings/000104_qr-only-without-quorum.md) | Public participation only without quorum | replaced |
| [000105](requirements/functional/meetings/meetings/000105_admit-guests.md) | The meeting lead admits each guest | approved |
| [000106](requirements/functional/meetings/meetings/000106_guest-modes.md) | Guests vote or only watch | approved |
| [000107](requirements/functional/meetings/meetings/000107_guest-view.md) | Guests see public TOPs only | approved |
| [000108](requirements/functional/meetings/meetings/000108_guest-pseudonyms.md) | Guest names become pseudonyms | approved |
| [000109](requirements/functional/meetings/meetings/000109_list-and-calendar.md) | The meeting list has a list and a calendar | replaced |
| [000345](requirements/functional/meetings/meetings/000345_gremium-rights.md) | Meeting rights are per team | approved |
| [000346](requirements/functional/meetings/meetings/000346_open-needs-keeper.md) | A meeting opens only with a protokollant | approved |
| [000347](requirements/functional/meetings/meetings/000347_keeper-periods.md) | A keeper period follows the current TOP | approved |
| [000348](requirements/functional/meetings/meetings/000348_vote-needs-state.md) | A vote on an Antrag needs the matching vote state | approved |
| [000349](requirements/functional/meetings/meetings/000349_aggregates-only.md) | Live data shows only aggregates | approved |
| [000351](requirements/functional/meetings/meetings/000351_join-code.md) | A join code is short and unambiguous | approved |
| [000353](requirements/functional/meetings/meetings/000353_guest-vote.md) | A vote with guests has no quorum | approved |
| [000418](requirements/functional/meetings/meetings/000418_calendar-popover.md) | The calendar subscription is on Sitzungen | replaced |
| [000419](requirements/functional/meetings/meetings/000419_gremium-delete.md) | A Gremium delete deletes its meetings | removed |
| [000448](requirements/functional/meetings/meetings/000448_vote-deleted-timeline.md) | The timeline shows a deleted vote | approved |
| [000449](requirements/functional/meetings/meetings/000449_delete-vote-count.md) | A meeting delete names the vote count | approved |
| [000450](requirements/functional/meetings/meetings/000450_no-global-meeting-key.md) | No global key manages meetings | replaced |
| [000574](requirements/functional/meetings/meetings/000574_live-viewers-avatar.md) | A live viewer shows with the own avatar | approved |
| [000861](requirements/functional/meetings/meetings/000861_freetext-top-description.md) | A free-text TOP takes a description that opens its text as a quote | approved |
| [000903](requirements/functional/meetings/meetings/000903_meeting-kind.md) | A meeting has a kind | approved |
| [000904](requirements/functional/meetings/meetings/000904_guests-may-vote.md) | Guest ballots are a team setting | approved |
| [000905](requirements/functional/meetings/meetings/000905_public-watch-with-quorum.md) | A team with a quorum can let guests only watch | approved |
| [000907](requirements/functional/meetings/meetings/000907_meeting-place-form.md) | A meeting has a place and a form | approved |
| [000918](requirements/functional/meetings/meetings/000918_late-invite-warning.md) | A late meeting date shows a warning | approved |
| [000920](requirements/functional/meetings/meetings/000920_unexcused-count.md) | The team page counts the unexcused absences of a term | approved |
| [000921](requirements/functional/meetings/meetings/000921_absence-notice.md) | The lead gets a mail before a member reaches the absence limit | approved |
| [000922](requirements/functional/meetings/meetings/000922_late-excuse.md) | A member can give an excuse after the meeting | approved |
| [000923](requirements/functional/meetings/meetings/000923_attendance-export.md) | The attendance of a team exports as XLSX | approved |
| [000940](requirements/functional/meetings/meetings/000940_repeat-names-first-meeting.md) | A repeat meeting names its first meeting | approved |
| [000941](requirements/functional/meetings/meetings/000941_absence-term-choice.md) | The absence count and the export offer each term | approved |
| [000943](requirements/functional/meetings/meetings/000943_late-excuse-notice.md) | A late excuse sends a mail to the lead | approved |
| [000946](requirements/functional/meetings/meetings/000946_one-present-count.md) | A meeting shows one count of present members | approved |
| [000948](requirements/functional/meetings/meetings/000948_term-start-per-gremium.md) | Each team with meetings has its own start month of the term | approved |
| [000951](requirements/functional/meetings/meetings/000951_attendance-until-final.md) | The lead corrects the attendance until the protocol is final | approved |
| [000982](requirements/functional/meetings/meetings/000982_closed-meeting-open-until-final.md) | A closed meeting stays open for corrections until its protocol is final | approved |
| [001140](requirements/functional/meetings/meetings/001140_top-duration.md) | A TOP carries an estimated duration | approved |
| [001141](requirements/functional/meetings/meetings/001141_agenda-time-plan.md) | The agenda shows a time plan from the durations | approved |
| [001142](requirements/functional/meetings/meetings/001142_plan-without-start.md) | Without a start time the agenda shows only durations | approved |
| [001143](requirements/functional/meetings/meetings/001143_live-plan.md) | A live Sitzung computes the plan of the open TOPs again | approved |
| [001144](requirements/functional/meetings/meetings/001144_planned-end-overrun.md) | The agenda shows no planned end and no overrun | approved |
| [001145](requirements/functional/meetings/meetings/001145_time-plan-internal.md) | The time plan stays internal | approved |
| [001310](requirements/functional/meetings/meetings/001310_attendance-pool-rows.md) | The attendance matrix shows the substitutes | approved |
| [001311](requirements/functional/meetings/meetings/001311_attendance-pool-cell.md) | A pool cell counts the pool seats | approved |
| [001312](requirements/functional/meetings/meetings/001312_attendance-average-pool-seats.md) | The attendance average counts the pool seats | approved |
| [001462](requirements/functional/meetings/meetings/001462_sheet-opens-for-voters.md) | The vote sheet opens by itself for a voter | approved |
| [001738](requirements/functional/meetings/meetings/001738_live-channel-reconnects.md) | The meeting page opens a dropped live channel again | approved |
| [001739](requirements/functional/meetings/meetings/001739_live-resync-on-return.md) | A live meeting page connects and reads again when the page returns | approved |
| [001804](requirements/functional/meetings/meetings/001804_vote-tab-final-protocol.md) | The vote tab shows for every person, always | approved |
| [001871](requirements/functional/meetings/meetings/001871_meetings-committee-param.md) | The meeting list reads the team filter from the URL | approved |
| [002980](requirements/functional/meetings/meetings/002980_member-reads-meeting-page.md) | A member reads the meeting on the meeting page | approved |
| [003318](requirements/functional/meetings/meetings/003318_edit-all.md) | A global right edits every meeting | replaced |
| [003417](requirements/functional/meetings/meetings/003417_meeting-list-row-menu.md) | Each row of the Sitzungen has the menu of its meeting page | approved |
| [003576](requirements/functional/meetings/meetings/003576_meeting-view-agenda-write.md) | team.meeting.view reads and team.meeting.edit prepares the meetings of a team | approved |
| [000115](requirements/functional/meetings/protocols/000115_keeper-permission.md) | The keeper holds team.protocol.edit | approved |
| [000116](requirements/functional/meetings/protocols/000116_finalize.md) | Finalize needs a closed meeting and team.protocol.finalize | approved |
| [000117](requirements/functional/meetings/protocols/000117_delete-draft-only.md) | Only a draft protocol is deleted | approved |
| [000118](requirements/functional/meetings/protocols/000118_pdf-name.md) | The PDF is named after the meeting | approved |
| [000119](requirements/functional/meetings/protocols/000119_signatures-one-page.md) | The signature block stays on one page | approved |
| [000120](requirements/functional/meetings/protocols/000120_election-ranking.md) | An election shows a ranking | approved |
| [000354](requirements/functional/meetings/protocols/000354_built-from-tops.md) | The protocol is built from the TOP texts | approved |
| [000355](requirements/functional/meetings/protocols/000355_public-variant.md) | A non-public TOP gives a second PDF | approved |
| [000356](requirements/functional/meetings/protocols/000356_render-before-commit.md) | A failed render keeps the draft | approved |
| [000357](requirements/functional/meetings/protocols/000357_roster-quorum.md) | The quorum of a protocol uses the counts of the close | approved |
| [000358](requirements/functional/meetings/protocols/000358_protocol-mail.md) | The protocol mail carries the PDF | approved |
| [000359](requirements/functional/meetings/protocols/000359_cd-variant.md) | The CD variant selects the layout | approved |
| [000360](requirements/functional/meetings/protocols/000360_text-is-data.md) | Protocol text is data, never code | approved |
| [000361](requirements/functional/meetings/protocols/000361_image-budget.md) | A protocol shows at most 48 images | approved |
| [000685](requirements/functional/meetings/protocols/000685_blackout-syntax.md) | Protocol text marks a segment for blackout | approved |
| [000686](requirements/functional/meetings/protocols/000686_blackout-unclosed.md) | An open blackout marker stops the finalize | approved |
| [000691](requirements/functional/meetings/protocols/000691_blackout-mail.md) | A marked segment sends the public PDF to the mailing list | approved |
| [000862](requirements/functional/meetings/protocols/000862_pdf-embed.md) | A protocol text embeds a PDF | approved |
| [000864](requirements/functional/meetings/protocols/000864_pdf-appendix.md) | The protocol PDF appends each embedded PDF as an Anlage | approved |
| [000865](requirements/functional/meetings/protocols/000865_pdf-watermark.md) | Each page of an Anlage has a watermark | approved |
| [000866](requirements/functional/meetings/protocols/000866_pdf-reference-link.md) | The place of an embedded PDF links to its Anlage | approved |
| [000867](requirements/functional/meetings/protocols/000867_pdf-public-variant.md) | The PDF of a non-public TOP stays internal | approved |
| [000868](requirements/functional/meetings/protocols/000868_pdf-budget.md) | A protocol holds at most 20 Anlagen | approved |
| [000870](requirements/functional/meetings/protocols/000870_top-time-recorded.md) | The move to a TOP records its time | approved |
| [000871](requirements/functional/meetings/protocols/000871_top-time-in-pdf.md) | The protocol PDF shows the time above each TOP | approved |
| [000872](requirements/functional/meetings/protocols/000872_time-note-syntax.md) | A protocol text marks a time note | approved |
| [000884](requirements/functional/meetings/protocols/000884_application-appendix.md) | An Antrag on the agenda is an Anlage of the protocol | approved |
| [000885](requirements/functional/meetings/protocols/000885_application-snapshot.md) | The Anlage holds the Antrag as the Sitzung treated it | approved |
| [000886](requirements/functional/meetings/protocols/000886_application-public-redaction.md) | The public Anlage blacks out the personal data | approved |
| [000908](requirements/functional/meetings/protocols/000908_protocol-header-place-form.md) | The protocol names the kind, the place and the form of the meeting | approved |
| [000916](requirements/functional/meetings/protocols/000916_circular-in-protocol.md) | The next protocol lists the Umlaufverfahren | replaced |
| [000924](requirements/functional/meetings/protocols/000924_protocol-approved.md) | A final protocol can be marked as approved | approved |
| [000925](requirements/functional/meetings/protocols/000925_protocol-draft-mail.md) | The keeper sends the protocol draft to the members | approved |
| [000934](requirements/functional/meetings/protocols/000934_circular-decisions-public.md) | A circular decision is public where the protocol is public | replaced |
| [000937](requirements/functional/meetings/protocols/000937_draft-mail-limits.md) | The draft mail waits for the end of the meeting and asks before a repeat | approved |
| [000950](requirements/functional/meetings/protocols/000950_protocol-draft-pdf.md) | The draft of a protocol reads as a PDF after the meeting | approved |
| [000952](requirements/functional/meetings/protocols/000952_finalize-asks-first.md) | The finalize of a protocol asks first | approved |
| [000965](requirements/functional/meetings/protocols/000965_blackout-block.md) | Protocol text marks a block for blackout | approved |
| [000966](requirements/functional/meetings/protocols/000966_blackout-block-attachments.md) | An attachment in a blackout block stays out of the public protocol | approved |
| [000970](requirements/functional/meetings/protocols/000970_known-names.md) | The known names are the persons of the platform | approved |
| [000983](requirements/functional/meetings/protocols/000983_final-protocol-back-to-draft.md) | A final protocol goes back to draft until it is approved | approved |
| [000997](requirements/functional/meetings/protocols/000997_sent-only-with-mail.md) | A protocol counts as sent only when its mail went out | approved |
| [002780](requirements/functional/meetings/protocols/002780_selection-format-bar.md) | A text selection shows a format bar | approved |
| [002781](requirements/functional/meetings/protocols/002781_selection-bar-formats.md) | The format bar holds the inline formats | approved |
| [002782](requirements/functional/meetings/protocols/002782_selection-bar-place.md) | The format bar shows below the selection | approved |
| [003007](requirements/functional/meetings/protocols/003007_protocol-signature-lines.md) | The signature lines of the protocol PDF are a setting of the Gremium | removed |
| [003019](requirements/functional/meetings/protocols/003019_finalize-and-send-apart.md) | Finalize and send are two actions | approved |
| [003153](requirements/functional/meetings/protocols/003153_protocol-names-delegates.md) | The protocol names a delegate with the represented members | approved |
| [000024](requirements/functional/meetings/voting/000024_every-vote-is-secret.md) | Every vote is secret | approved |
| [000025](requirements/functional/meetings/voting/000025_ballot-does-not-change.md) | A cast ballot does not change | approved |
| [000026](requirements/functional/meetings/voting/000026_tie-rejects-motion.md) | A tie rejects a motion | approved |
| [000027](requirements/functional/meetings/voting/000027_election-tie-by-lot.md) | A tie in an election is decided by lot | approved |
| [000028](requirements/functional/meetings/voting/000028_protokollant-opens-and-closes.md) | Only the protokollant opens and closes a meeting vote | approved |
| [000029](requirements/functional/meetings/voting/000029_delete-only-draft-or-cancelled.md) | A vote can be deleted only as draft or cancelled | replaced |
| [000030](requirements/functional/meetings/voting/000030_vote-in-gremium-of-antrag.md) | A vote on an Antrag belongs to the team of the Antrag | approved |
| [000031](requirements/functional/meetings/voting/000031_poll-shows-only-counts.md) | A poll shows only counts | approved |
| [000378](requirements/functional/meetings/voting/000378_db-serializes-cast.md) | The database serializes ballots | approved |
| [000379](requirements/functional/meetings/voting/000379_close-with-branch.md) | The close and its branch commit together | approved |
| [000380](requirements/functional/meetings/voting/000380_quorum-close.md) | An unmet quorum blocks the manual close | approved |
| [000381](requirements/functional/meetings/voting/000381_eligible-count.md) | The eligible count comes from the roster | approved |
| [000382](requirements/functional/meetings/voting/000382_delegation-ballot.md) | A delegation ballot is a ballot of its own | approved |
| [000894](requirements/functional/meetings/voting/000894_members-majority.md) | A vote can need the majority of the members | approved |
| [000895](requirements/functional/meetings/voting/000895_members-two-thirds.md) | A vote can need two thirds of the members | approved |
| [000896](requirements/functional/meetings/voting/000896_members-rule-fails-closed.md) | A members rule without an eligible count rejects | approved |
| [000897](requirements/functional/meetings/voting/000897_majority-rule-choice.md) | The vote form offers five majority rules | approved |
| [000898](requirements/functional/meetings/voting/000898_members-rule-no-guests.md) | A vote with a members rule has no guest ballots | approved |
| [000899](requirements/functional/meetings/voting/000899_plan-vote-members-majority.md) | The vote on a Haushaltsplan uses the rule of the settings | approved |
| [000900](requirements/functional/meetings/voting/000900_quorum-counts-present.md) | The quorum of a meeting vote counts the present members | approved |
| [000901](requirements/functional/meetings/voting/000901_quorum-min-present.md) | A team can need a least number of present members | approved |
| [000902](requirements/functional/meetings/voting/000902_repeat-quorum.md) | A Wiederholungssitzung has its own quorum | approved |
| [000912](requirements/functional/meetings/voting/000912_election-members-majority.md) | An election for one seat can need the majority of the members | approved |
| [000914](requirements/functional/meetings/voting/000914_circular-vote.md) | A team can decide by Umlaufverfahren | approved |
| [000915](requirements/functional/meetings/voting/000915_circular-objection.md) | An objection ends an Umlaufverfahren | approved |
| [000932](requirements/functional/meetings/voting/000932_one-cast-for-all-ballots.md) | One cast counts for the own ballot and all represented ballots | approved |
| [000933](requirements/functional/meetings/voting/000933_turnout-counts-persons.md) | The turnout of a running vote counts persons | approved |
| [000935](requirements/functional/meetings/voting/000935_quorum-not-per-vote.md) | A vote takes its quorum from the team | approved |
| [000936](requirements/functional/meetings/voting/000936_cancelled-circular-in-list.md) | The vote list shows a circular vote that an objection ended | approved |
| [000939](requirements/functional/meetings/voting/000939_member-count-at-open.md) | A vote without a meeting counts the members at its open | approved |
| [000944](requirements/functional/meetings/voting/000944_circular-mails.md) | A circular vote sends a mail at its open and before its end | approved |
| [000947](requirements/functional/meetings/voting/000947_objection-button.md) | The objection to a circular vote is a button | approved |
| [000949](requirements/functional/meetings/voting/000949_circular-in-decisions-only.md) | A circular decision shows in the list of decisions and in no protocol | approved |
| [000971](requirements/functional/meetings/voting/000971_election-three-rounds.md) | An election by the majority of the members has up to three Wahlgänge | approved |
| [000993](requirements/functional/meetings/voting/000993_repeat-vote-way-back.md) | A repeated application vote moves the application in one step and has a way back | approved |
| [000994](requirements/functional/meetings/voting/000994_one-open-vote.md) | A meeting has one open vote at a time | approved |
| [000995](requirements/functional/meetings/voting/000995_cancelled-vote-frees-item.md) | A cancelled vote does not block the vote of an application item | approved |
| [000996](requirements/functional/meetings/voting/000996_round-and-repeat-lock.md) | The next Wahlgang and the repeat of an election lock each other | approved |
| [003140](requirements/functional/meetings/voting/003140_closed-vote-deletable.md) | A closed vote can be deleted | approved |
| [003141](requirements/functional/meetings/voting/003141_deleted-vote-reopens-application.md) | The delete of a closed vote moves its application back into the vote state | approved |
| [003142](requirements/functional/meetings/voting/003142_final-protocol-blocks-vote-delete.md) | A final protocol blocks the delete of its votes and a draft loses the callout | approved |
| [003143](requirements/functional/meetings/voting/003143_vote-delete-audit-keeps-result.md) | The audit entry of a deleted closed vote keeps the question, the result and the counts | approved |
| [003144](requirements/functional/meetings/voting/003144_delete-newest-vote-first.md) | A vote with a repeat or a next Wahlgang is deleted after it | approved |
| [003145](requirements/functional/meetings/voting/003145_plan-vote-delete-resets-step.md) | The delete of a closed Haushaltsplan vote resets its step | approved |
| [003146](requirements/functional/meetings/voting/003146_vote-delete-dialog.md) | The delete of a vote asks with its question and result | approved |
| [003430](requirements/functional/meetings/voting/003430_vote-list-row-menu.md) | Each row of the Abstimmungen has the menu of its vote | approved |
| [003514](requirements/functional/organisation/model/003514_everything-a-team.md) | Each group of persons is a team | approved |
| [003515](requirements/functional/organisation/model/003515_team-features.md) | A team has five features that are on or off | approved |
| [003516](requirements/functional/organisation/model/003516_feature-off-keeps-data.md) | A feature that is switched off keeps its data | approved |
| [003517](requirements/functional/organisation/model/003517_role-in-team.md) | A role belongs to exactly one team | approved |
| [003518](requirements/functional/organisation/model/003518_membership.md) | A person holds a role through a membership | approved |
| [003519](requirements/functional/organisation/model/003519_team-member.md) | A member of a team holds a valid role of it | approved |
| [003520](requirements/functional/organisation/model/003520_role-acts-by-permissions.md) | A role acts only through its permissions | approved |
| [003524](requirements/functional/organisation/model/003524_substitute-role.md) | A substitute holds a role with team.vote.substitute | approved |
| [003525](requirements/functional/organisation/model/003525_migration-keeps-ids.md) | The migration to teams keeps the ids | approved |
| [003526](requirements/functional/organisation/model/003526_admin-teams.md) | org.admin.team.manage manages the teams | approved |
| [003527](requirements/functional/organisation/model/003527_teams-page.md) | The page Teams lists the teams and each team has one page | approved |
| [003528](requirements/functional/organisation/model/003528_admin-roles-area.md) | The admin area Rollen has the tabs Rollen and Zuordnungen | approved |
| [003529](requirements/functional/organisation/model/003529_root-team.md) | Exactly one team is the root team | approved |
| [003530](requirements/functional/organisation/model/003530_parent-orders-list.md) | The parent of a team only orders the list of teams | approved |
| [003531](requirements/functional/organisation/model/003531_team-slug.md) | Each team has a unique slug | removed |
| [003532](requirements/functional/organisation/model/003532_substitutes-need-meetings.md) | The feature substitutes needs the feature meetings | approved |
| [003533](requirements/functional/organisation/model/003533_new-team-features.md) | A new team starts with board and info | approved |
| [003534](requirements/functional/organisation/model/003534_feature-off-404.md) | A feature that is off answers 404 to each person | approved |
| [003535](requirements/functional/organisation/model/003535_meetings-off-blocked.md) | A switch-off of meetings needs a team without running use | approved |
| [003536](requirements/functional/organisation/model/003536_feature-off-hidden.md) | The data of a feature that is off shows in no place | approved |
| [003537](requirements/functional/organisation/model/003537_permission-catalogue.md) | One permission catalogue gives each permission a scope | approved |
| [003538](requirements/functional/organisation/model/003538_permission-scope.md) | A permission of the scope team acts only in the team of its role | approved |
| [003539](requirements/functional/organisation/model/003539_admin-role.md) | The role admin of the root team holds each organisation permission | approved |
| [003540](requirements/functional/organisation/model/003540_implicit-member-role.md) | Each active account holds the role member of the root team without a membership | approved |
| [003542](requirements/functional/organisation/model/003542_roles-add-up.md) | The permissions of the roles of a person add up | approved |
| [003543](requirements/functional/organisation/model/003543_voting-member.md) | A voting member holds team.vote.cast in the team | approved |
| [003545](requirements/functional/organisation/model/003545_new-team-roles.md) | A new team gets the roles Leitung and Mitglied | approved |
| [003546](requirements/functional/organisation/model/003546_role-edit-rights.md) | org.admin.role.manage edits each role and team.role.manage edits the roles of its team | approved |
| [003555](requirements/functional/organisation/model/003555_oidc-sync.md) | The OIDC sync starts and ends the memberships with the source oidc | approved |
| [003556](requirements/functional/organisation/model/003556_oidc-sync-triggers.md) | The OIDC sync runs at each event that can change a role from the IdP | approved |
| [003557](requirements/functional/organisation/model/003557_holder-query-date.md) | The holder query answers today without inactive accounts and the past with them | approved |
| [003559](requirements/functional/organisation/model/003559_flow-role-picker.md) | The flow editor offers the roles of all teams | approved |
| [003560](requirements/functional/organisation/model/003560_migration-rows.md) | The migration makes roles, memberships and OIDC mappings from the old rows | approved |
| [003561](requirements/functional/organisation/model/003561_migration-features.md) | The migration switches on the features that a team used | approved |
| [003562](requirements/functional/organisation/model/003562_migration-permissions.md) | The migration renames, joins and splits the permissions of the old model | approved |
| [003563](requirements/functional/organisation/model/003563_represented-members.md) | A substitute membership can name the voting members that it represents | approved |
| [003564](requirements/functional/organisation/model/003564_old-tables-stay.md) | The team migration deletes the eleven old tables | approved |
| [003565](requirements/functional/organisation/model/003565_make-team.md) | Only org.admin.team.manage makes a team and changes its name | approved |
| [003566](requirements/functional/organisation/model/003566_team-delete.md) | Only a team without history is deleted | approved |
| [003567](requirements/functional/organisation/model/003567_team-archive.md) | org.admin.team.manage archives a team and ends its memberships | approved |
| [003568](requirements/functional/organisation/model/003568_archived-team-readonly.md) | An archived team is read-only and out of the lists | approved |
| [003569](requirements/functional/organisation/model/003569_switch-features.md) | Only org.admin.team.manage switches the features of a team | approved |
| [003570](requirements/functional/organisation/model/003570_archive-blocked.md) | A team in use by the IdP or by a meeting is not archived | approved |
| [003571](requirements/functional/organisation/model/003571_teams-nav-visibility.md) | The entry Teams shows for each signed-in account | approved |
| [003572](requirements/functional/organisation/model/003572_members-tab.md) | The tab Mitglieder lists the members by role and the substitutes apart | approved |
| [003573](requirements/functional/organisation/model/003573_old-role-addresses.md) | An old address of a role page or of the admin page of the teams opens the new place | approved |
| [003574](requirements/functional/organisation/model/003574_team-visibility.md) | A team is visible to the holders of team.view and to org.admin.team.manage | approved |
| [003575](requirements/functional/organisation/model/003575_no-all-keys.md) | No permission key gives a right in all teams | approved |
| [003577](requirements/functional/organisation/model/003577_write-includes-read.md) | A permission that writes includes the permission that reads | approved |
| [003578](requirements/functional/organisation/model/003578_root-role-no-vote.md) | A role of the root team holds neither team.vote.cast nor team.vote.substitute | approved |
| [003583](requirements/functional/organisation/model/003583_team-manage-and-roles.md) | The permission team.manage does not exist and team.role.manage changes the roles of a team | approved |
| [003593](requirements/functional/organisation/model/003593_permission-key-form.md) | A permission key names its scope, its object and its action | approved |
| [003596](requirements/functional/organisation/model/003596_migration-key-names.md) | The migration gives each stored permission key its new name | approved |
| [003597](requirements/functional/organisation/model/003597_admin-teams-page.md) | The Verwaltung has the page Teams | approved |
| [003598](requirements/functional/organisation/model/003598_admin-teams-settings.md) | The own page of a team in the Verwaltung changes each setting of the team | approved |
| [003599](requirements/functional/organisation/model/003599_admin-teams-make-archive-delete.md) | The page Teams of the Verwaltung makes, archives and deletes a team | approved |
| [003703](requirements/functional/organisation/model/003703_migration-stored-names.md) | The migration gives each stored name with Gremium or committee its new name | approved |
| [003704](requirements/functional/organisation/model/003704_one-oidc-mapping.md) | One kind of OIDC mapping links an OIDC group to a role | approved |
| [003706](requirements/functional/organisation/model/003706_holder-query.md) | One query answers who holds a role or a permission on a date | approved |
| [003707](requirements/functional/organisation/model/003707_roleis-any-role.md) | The guards roleIs and applicantRoleIs check a role of any team | approved |
| [003708](requirements/functional/organisation/model/003708_member-rights-need-team-view.md) | A member needs team.view for the rights that name no permission | approved |
| [003709](requirements/functional/organisation/model/003709_old-member-role-basis.md) | The migration gives the permissions of the old global role member to the role member | approved |
| [003710](requirements/functional/organisation/model/003710_oidc-mapping-conditions.md) | An OIDC mapping can need a second group and can name groups that stop it | removed |
| [003711](requirements/functional/organisation/model/003711_migration-oidc-conditions.md) | The migration writes the OIDC mappings so that the sync gives the roles of before | removed |
| [003712](requirements/functional/organisation/model/003712_downgrade-used-root-team.md) | The downgrade of the team migration keeps the data of a used root team | approved |
| [003902](requirements/functional/organisation/model/003902_roles-tab-list.md) | The tab Rollen lists the roles of one team, the same way for each team | approved |
| [003903](requirements/functional/organisation/model/003903_role-page.md) | A role is changed only on its own page | approved |
| [003904](requirements/functional/organisation/model/003904_mappings-tab.md) | The tab Zuordnungen shows one entry for each OIDC group | approved |
| [000170](requirements/functional/public/public-pages/000170_no-public-meetings.md) | Meetings are never public | replaced |
| [000171](requirements/functional/public/public-pages/000171_public-protocols.md) | Only final protocols of teams with public protocols are public | approved |
| [000172](requirements/functional/public/public-pages/000172_public-protocol-content.md) | A public protocol has no names and no non-public TOPs | approved |
| [000173](requirements/functional/public/public-pages/000173_noindex.md) | Public pages are not indexed | approved |
| [000589](requirements/functional/public/public-pages/000589_login-choice.md) | Anmelden offers the account login and the e-mail link | approved |
| [000687](requirements/functional/public/public-pages/000687_blackout-public.md) | The public variants black out a marked segment | approved |
| [000887](requirements/functional/public/public-pages/000887_blackout-bar-baseline.md) | A black bar in the PDF sits on the baseline of its line | approved |
| [000926](requirements/functional/public/public-pages/000926_public-decisions.md) | The decisions of a public team are public | approved |
| [000945](requirements/functional/public/public-pages/000945_public-decisions-last-result.md) | The public decisions show the last result of a TOP | approved |
| [000967](requirements/functional/public/public-pages/000967_blackout-block-public.md) | The public variants show a blackout block as one bar | approved |
| [001303](requirements/functional/public/public-pages/001303_public-pages-in-navigation.md) | The navigation leads a signed-in person to the public pages | replaced |
| [002400](requirements/functional/public/public-pages/002400_protocols-per-gremium.md) | The public protocols have one page per team | approved |
| [002401](requirements/functional/public/public-pages/002401_decisions-per-gremium.md) | The public decisions have one page per team | approved |
| [002402](requirements/functional/public/public-pages/002402_gremium-pages-link-each-other.md) | The protocols page and the decisions page do not link each other | approved |
| [002403](requirements/functional/public/public-pages/002403_unknown-gremium-page.md) | An unknown team page shows that it has no protocols | approved |
| [002404](requirements/functional/public/public-pages/002404_committee-query-redirect.md) | An old team filter link opens the page of the team | approved |
| [003495](requirements/functional/public/public-pages/003495_no-public-group.md) | The navigation of a signed-in person has no group Öffentlich | approved |
| [003499](requirements/functional/public/public-pages/003499_login-tiles.md) | Anmelden shows two tiles side by side | approved |
| [003500](requirements/functional/public/public-pages/003500_crumbs-in-header.md) | The public header shows the crumbs as a path button group | approved |
| [003502](requirements/functional/public/public-pages/003502_protocols-list-detail.md) | The protocols of a team are a list beside the open protocol | approved |
| [003503](requirements/functional/public/public-pages/003503_decisions-list-detail.md) | The decisions of a team are a list beside the open decision | approved |
| [003521](requirements/functional/public/public-pages/003521_start-decisions-tile.md) | The start page has a tile "Beschlüsse" | approved |
| [003522](requirements/functional/public/public-pages/003522_decision-pane-layout.md) | The panes of a decision and a protocol have their action in the page header | approved |
| [000524](requirements/non-functional/accessibility/documents/000524_protocol-pdf-ua.md) | The protocol PDF is tagged as PDF/UA-1 | approved |
| [000525](requirements/non-functional/accessibility/documents/000525_mail-plain-text.md) | Each mail has a plain text part | approved |
| [000521](requirements/non-functional/accessibility/interaction/000521_no-cognitive-test.md) | The login and the captcha need no cognitive test | approved |
| [002783](requirements/non-functional/accessibility/interaction/002783_selection-bar-keyboard.md) | The format bar works with the keyboard | approved |
| [000216](requirements/non-functional/accessibility/language/000216_i18n-parity.md) | German and English texts are complete | replaced |
| [000501](requirements/non-functional/accessibility/perception/000501_accent-contrast.md) | An admin accent colour keeps the contrast | approved |
| [003278](requirements/non-functional/accessibility/perception/003278_attendance-matrix-very-high-contrast.md) | The attendance matrix follows very high contrast | approved |
| [000495](requirements/non-functional/accessibility/statement/000495_statement-page.md) | A public page holds the accessibility statement | approved |
| [000496](requirements/non-functional/accessibility/statement/000496_statement-link.md) | Every page links to the accessibility statement | approved |
| [000497](requirements/non-functional/accessibility/statement/000497_barrier-report.md) | A user can report a barrier as a ticket | replaced |
| [003281](requirements/non-functional/accessibility/statement/003281_barrier-link.md) | Barriere melden opens the address of Problem melden | approved |
| [000394](requirements/non-functional/compatibility/deploy/000394_migrate-first.md) | A deploy runs the migration first | approved |
| [000435](requirements/non-functional/compatibility/deploy/000435_caddy-edge.md) | Caddy is the edge proxy | approved |
| [000627](requirements/non-functional/compatibility/deploy/000627_deploy-reports-schema-drift.md) | A deploy reports a schema that differs from the models | approved |
| [000975](requirements/non-functional/compatibility/deploy/000975_worker-watchdog.md) | A worker that hangs ends its process | approved |
| [000978](requirements/non-functional/compatibility/deploy/000978_build-downloads.md) | An image build fetches no signing key and repeats a download | approved |
| [000981](requirements/non-functional/compatibility/deploy/000981_pinned-digests.md) | Images and CI actions are pinned by digest | approved |
| [000592](requirements/non-functional/compatibility/links/000592_old-german-urls.md) | An old German URL redirects to its English URL | approved |
| [002150](requirements/non-functional/compatibility/pwa/002150_app-version-header.md) | Every answer of the server carries the app version | approved |
| [002340](requirements/non-functional/compatibility/pwa/002340_reload-loads-page-from-network.md) | The reload to a new app version loads the page from the network | approved |
| [002341](requirements/non-functional/compatibility/pwa/002341_version-check-on-return.md) | The app checks the version when the page comes back | approved |
| [003272](requirements/non-functional/compatibility/pwa/003272_manifest-per-scheme.md) | The API serves the manifest in three colour schemes | approved |
| [003273](requirements/non-functional/compatibility/pwa/003273_server-unreachable-bar.md) | The offline bar shows when the server is unreachable | approved |
| [000190](requirements/non-functional/performance/loading/000190_batch-reads.md) | A list reads its rows in one request | approved |
| [000847](requirements/non-functional/performance/loading/000847_read-after-write-is-fresh.md) | A read after a write does not stand on a read from before it | approved |
| [001280](requirements/non-functional/performance/loading/001280_skeleton-until-logos.md) | The Teams list shows its skeleton until the logos have loaded | approved |
| [002000](requirements/non-functional/performance/loading/002000_read-ahead-on-intent.md) | A list reads the details of a row ahead only on a sign of intent | approved |
| [002001](requirements/non-functional/performance/loading/002001_navigation-marks-one-read.md) | The marks of the navigation come in one read, not on every page change | approved |
| [002003](requirements/non-functional/performance/loading/002003_lazy-editor-and-texts.md) | The Markdown editor loads in a chunk of its own | approved |
| [002004](requirements/non-functional/performance/loading/002004_api-workers.md) | The API serves requests in four processes | approved |
| [003136](requirements/non-functional/performance/loading/003136_flow-layouter-loads-with-flow.md) | The flow editor loads the layouter while it reads the flow | approved |
| [002002](requirements/non-functional/performance/rendering/002002_zoneless.md) | The app runs its change detection without zone.js | approved |
| [002160](requirements/non-functional/performance/rendering/002160_scroll-without-check.md) | A scroll event runs no change detection | approved |
| [002161](requirements/non-functional/performance/rendering/002161_reads-before-writes.md) | Layout reads wait for the render and come before the writes of a frame | approved |
| [002406](requirements/non-functional/performance/rendering/002406_no-root-has-on-scroll.md) | No :has() at the page root | approved |
| [002407](requirements/non-functional/performance/rendering/002407_fab-fold-without-layout.md) | The FAB fold runs between two measured sizes and ends in the folded layout | approved |
| [003135](requirements/non-functional/performance/rendering/003135_flow-layout-in-worker.md) | The flow layout runs in a web worker | approved |
| [000185](requirements/non-functional/privacy/personal-data/000185_no-raw-ids.md) | The UI shows no raw IDs | approved |
| [000186](requirements/non-functional/privacy/personal-data/000186_no-plain-ip.md) | The login audit has no plain IP address | approved |
| [000187](requirements/non-functional/privacy/personal-data/000187_guest-pseudonyms.md) | Guests get pseudonyms | replaced |
| [000188](requirements/non-functional/privacy/personal-data/000188_anonymize.md) | Personal data can be anonymized | approved |
| [000290](requirements/non-functional/privacy/personal-data/000290_no-pii-in-audit.md) | An audit entry holds no personal data | approved |
| [000311](requirements/non-functional/privacy/personal-data/000311_mail-logs.md) | Mail logs hold no personal data | approved |
| [000384](requirements/non-functional/privacy/personal-data/000384_snapshot-no-pii.md) | A config snapshot holds no personal data | approved |
| [000404](requirements/non-functional/privacy/personal-data/000404_markdown-images.md) | Markdown images are outside erasure and export | approved |
| [000456](requirements/non-functional/privacy/personal-data/000456_retention-cron.md) | Terminal Anträge are anonymized after the retention time | approved |
| [003262](requirements/non-functional/privacy/personal-data/003262_nextcloud-account-data.md) | Linked Nextcloud accounts follow the privacy rules | approved |
| [000179](requirements/non-functional/security/access/000179_public-allowlist.md) | A public route is on the allowlist | approved |
| [000180](requirements/non-functional/security/access/000180_public-abuse-guard.md) | Public input is protected against abuse | approved |
| [000275](requirements/non-functional/security/access/000275_oauth-pkce.md) | The OAuth flow needs PKCE and a loopback redirect | approved |
| [000276](requirements/non-functional/security/access/000276_no-tokens-in-js.md) | Tokens never reach JavaScript | approved |
| [000277](requirements/non-functional/security/access/000277_hashed-tokens.md) | Tokens are stored only as hashes | approved |
| [000278](requirements/non-functional/security/access/000278_anti-enumeration.md) | A magic-link request does not reveal accounts | approved |
| [000279](requirements/non-functional/security/access/000279_oidc-discovery.md) | OIDC endpoints come from discovery | approved |
| [000304](requirements/non-functional/security/access/000304_no-token-backup.md) | No agent token reaches a backup | replaced |
| [000350](requirements/non-functional/security/access/000350_socket-origin.md) | A meeting socket checks the origin | approved |
| [000352](requirements/non-functional/security/access/000352_guest-device.md) | A guest joins with one device | approved |
| [000453](requirements/non-functional/security/access/000453_csrf-token.md) | Cookie writes need the CSRF token | approved |
| [000460](requirements/non-functional/security/access/000460_default-write-limit.md) | Writes have a default rate limit | approved |
| [000463](requirements/non-functional/security/access/000463_scope-caps-gremium-rights.md) | A scope caps every team right of a token | approved |
| [000470](requirements/non-functional/security/access/000470_audit-read-global.md) | The audit read is global | approved |
| [000472](requirements/non-functional/security/access/000472_public-application-post.md) | The public Antrag POST is protected | replaced |
| [000590](requirements/non-functional/security/access/000590_email-session-live-check.md) | An e-mail session reads its Anträge at each request | approved |
| [000976](requirements/non-functional/security/access/000976_pdf-render-limit.md) | A PDF made on request has a rate limit | approved |
| [000977](requirements/non-functional/security/access/000977_observer-add-limit.md) | Adding observers has a rate limit | approved |
| [000178](requirements/non-functional/security/files/000178_stream-downloads.md) | Downloads stream through the API | approved |
| [000181](requirements/non-functional/security/files/000181_scan-uploads.md) | Uploaded files are scanned | approved |
| [000264](requirements/non-functional/security/files/000264_invoice-download.md) | An invoice file is served as a download | approved |
| [000305](requirements/non-functional/security/files/000305_restore-paths.md) | A restore writes only inside the bucket | approved |
| [000343](requirements/non-functional/security/files/000343_display-name.md) | A file name is cleaned | approved |
| [000344](requirements/non-functional/security/files/000344_image-reencode.md) | Markdown images are re-encoded | approved |
| [000372](requirements/non-functional/security/files/000372_branding-checks.md) | Branding logos are checked by their bytes | approved |
| [000373](requirements/non-functional/security/files/000373_cd-logo-download.md) | A CD logo is served as a download | approved |
| [000388](requirements/non-functional/security/files/000388_token-file.md) | The MCP token file is private | approved |
| [000469](requirements/non-functional/security/files/000469_invoice-xml-no-entities.md) | The ZUGFeRD XML parser resolves no entities | approved |
| [000869](requirements/non-functional/security/files/000869_pdf-upload.md) | An embedded PDF is checked on upload | approved |
| [000979](requirements/non-functional/security/files/000979_embedded-pdf-read-right.md) | An embedded PDF needs the read right of its Sitzung | approved |
| [001083](requirements/non-functional/security/files/001083_framable-pdf-preview.md) | A file that the viewer shows has a sandboxed inline preview | approved |
| [003409](requirements/non-functional/security/files/003409_print-blob-frame.md) | The SPA may frame a blob for the print of the file viewer | approved |
| [000183](requirements/non-functional/security/integrity/000183_audit-chain.md) | The audit log is append-only | approved |
| [000184](requirements/non-functional/security/integrity/000184_sandboxed-mail.md) | Mail templates run sandboxed | approved |
| [000295](requirements/non-functional/security/integrity/000295_canonical-hash.md) | The hash input is canonical | approved |
| [000296](requirements/non-functional/security/integrity/000296_secret-hidden.md) | A webhook secret is never shown | approved |
| [000297](requirements/non-functional/security/integrity/000297_signature.md) | A webhook request is signed with a timestamp | approved |
| [000393](requirements/non-functional/security/integrity/000393_db-roles.md) | Database roles are separated | approved |
| [002810](requirements/non-functional/security/integrity/002810_secrets-sealed.md) | A secret of an integration is sealed in the database | approved |
| [002811](requirements/non-functional/security/integrity/002811_secrets-key.md) | The key of the sealed secrets comes from the deploy | approved |
| [000182](requirements/non-functional/security/network/000182_webhook-ssrf.md) | The webhook SSRF guard runs at send time | approved |
| [000335](requirements/non-functional/security/network/000335_avatar-fetch.md) | The avatar fetch is fixed and limited | approved |
| [000389](requirements/non-functional/security/network/000389_typst-isolated.md) | The render service has no network egress | removed |
| [000391](requirements/non-functional/security/network/000391_host-ports.md) | Only two ports are bound on the host | approved |
| [000392](requirements/non-functional/security/network/000392_forwarded-ips.md) | Forwarded headers come only from the proxy | approved |
| [000454](requirements/non-functional/security/network/000454_api-security-headers.md) | The API sends strict security headers and no CORS | approved |
| [000466](requirements/non-functional/security/network/000466_webhook-host-allowlist.md) | Webhook targets can be limited to a host list | approved |
| [002514](requirements/non-functional/security/network/002514_paperless-host-allowlist.md) | The Paperless address needs a host from the deploy settings | approved |
| [002515](requirements/non-functional/security/network/002515_paperless-token-secret.md) | The Paperless token never leaves the server | approved |
| [002744](requirements/non-functional/security/network/002744_ticket-mail-host-allowlist.md) | The hosts of a Postfach need the deploy settings | removed |
| [002745](requirements/non-functional/security/network/002745_ticket-mail-tls.md) | The platform talks to a mail server only through TLS | removed |
| [002746](requirements/non-functional/security/network/002746_ticket-mail-password.md) | No read returns the password of a Postfach | removed |
| [002817](requirements/non-functional/security/network/002817_push-token-not-logged.md) | An access log holds no token of a path | approved |
| [003100](requirements/non-functional/security/network/003100_pretix-mollie-hosts.md) | The pretix and Mollie clients call only allowed hosts | approved |
| [003101](requirements/non-functional/security/network/003101_pretix-mollie-tokens.md) | The pretix and Mollie tokens never leave the server | approved |
| [003252](requirements/non-functional/security/network/003252_nextcloud-clouds-from-env.md) | The allowed Nextcloud instances come from the deploy settings | approved |
| [003391](requirements/non-functional/security/network/003391_web-link-address.md) | A linked web address is https on port 443 with an allowed host | approved |
| [003392](requirements/non-functional/security/network/003392_web-link-host-match.md) | A host entry matches its host exactly, and `*.` matches the subdomains | approved |
| [003393](requirements/non-functional/security/network/003393_web-link-no-fetch.md) | The server never calls a linked web address | approved |
| [000668](requirements/non-functional/usability/controls/000668_fiscal-year-chip.md) | The fiscal year is chosen with a chip | approved |
| [000676](requirements/non-functional/usability/controls/000676_tickets-word-in-admin.md) | Verwaltung says "Tickets" | removed |
| [000931](requirements/non-functional/usability/controls/000931_back-closes-budget-dialogs.md) | The dialogs of the Haushalt close on Back | approved |
| [002163](requirements/non-functional/usability/controls/002163_bar-pill-at-press.md) | The pill of the navigation bar moves at the press | approved |
| [002164](requirements/non-functional/usability/controls/002164_ripple-in-surface.md) | The ripple is the ripple of Angular Material inside the pressed surface | approved |
| [002570](requirements/non-functional/usability/controls/002570_one-icon-look-in-a-group.md) | Every icon of a button group has one size and one colour | approved |
| [002581](requirements/non-functional/usability/controls/002581_select-in-form-fills-row.md) | A multiple choice in a form fills its row and names its values | approved |
| [002582](requirements/non-functional/usability/controls/002582_webhook-needs-name.md) | The webhook dialog saves only with a name and a valid URL | approved |
| [003284](requirements/non-functional/usability/controls/003284_multi-select-lists.md) | The lists with a multiple selection | approved |
| [003297](requirements/non-functional/usability/controls/003297_todo-rename-in-place.md) | A to-do title and a checklist item are renamed in place | approved |
| [000199](requirements/non-functional/usability/layout/000199_footer.md) | The footer shows only on start and public pages | replaced |
| [000530](requirements/non-functional/usability/layout/000530_phone-start-search-pinned.md) | The search bar of the start page stays at the top on the phone | replaced |
| [000624](requirements/non-functional/usability/layout/000624_start-work-list-sticky-head.md) | The work list on Start keeps its column header and cuts at the window edge | replaced |
| [001313](requirements/non-functional/usability/layout/001313_attendance-pool-row-group.md) | The pool substitutes are an own row group | approved |
| [001480](requirements/non-functional/usability/layout/001480_admin-list-detail.md) | Verwaltung and Konto are ordinary list/detail pages | approved |
| [001482](requirements/non-functional/usability/layout/001482_admin-editors-full-width.md) | The form editor and the flow editor open without the list | replaced |
| [002162](requirements/non-functional/usability/layout/002162_section-switch-at-once.md) | A switch between sections shows the new section at once | approved |
| [002590](requirements/non-functional/usability/layout/002590_role-matrix-one-line-per-role.md) | Each role of the role matrix is one line | replaced |
| [002610](requirements/non-functional/usability/layout/002610_settings-no-change-date.md) | A settings screen of Verwaltung shows no change date | approved |
| [002690](requirements/non-functional/usability/layout/002690_admin-lists-like-users.md) | Every list page of Verwaltung looks like Benutzer | approved |
| [002800](requirements/non-functional/usability/layout/002800_phone-dock-sheets-full-screen.md) | A sheet from the phone dock of a meeting opens over the whole screen | approved |
| [002902](requirements/non-functional/usability/layout/002902_delegation-search-pinned.md) | The delegation dialogs pin the search | approved |
| [002903](requirements/non-functional/usability/layout/002903_delegation-pick-rows.md) | The delegation dialogs use the pick rows | approved |
| [002904](requirements/non-functional/usability/layout/002904_delegation-vote-line.md) | The delegation dialog says that the vote moves | removed |
| [002905](requirements/non-functional/usability/layout/002905_pick-dialog-tight-body.md) | A dialog with a search or a list has a tight body | approved |
| [003138](requirements/non-functional/usability/layout/003138_pane-back-arrow.md) | A sub-page in the pane has a back arrow before its title | approved |
| [003170](requirements/non-functional/usability/layout/003170_admin-editors-in-detail-pane.md) | The form editor and the flow editor open in the detail pane | approved |
| [003171](requirements/non-functional/usability/layout/003171_form-editor-tabs.md) | The form editor shows its parts as tabs | approved |
| [003172](requirements/non-functional/usability/layout/003172_flow-inspector-over-canvas.md) | The flow inspector opens in the side sheet of the app | approved |
| [003274](requirements/non-functional/usability/layout/003274_bottom-bar-entries.md) | The phone bottom bar shows four fixed entries | approved |
| [003275](requirements/non-functional/usability/layout/003275_attendance-matrix-row-group.md) | The attendance matrix looks like a row group | approved |
| [003496](requirements/non-functional/usability/layout/003496_info-content.md) | The menu Info shows the copyright line and the legal links of the branding | approved |
| [003498](requirements/non-functional/usability/layout/003498_start-full-width.md) | The start page uses the full width | approved |
| [000963](protocols/integrations/webhooks/000963_webhook-delivery.md) | A webhook delivery is a signed JSON POST | replaced |
| [003701](protocols/integrations/webhooks/003701_webhook-delivery.md) | A webhook delivery is a signed JSON POST | approved |
| [000068](style/backend/database/000068_hash-revision.md) | A migration has a hash ID | approved |
| [000069](style/backend/database/000069_one-head.md) | Alembic has one head | approved |
| [000070](style/backend/database/000070_idempotent-tables.md) | A migration that adds a table is idempotent | approved |
| [000071](style/backend/database/000071_data-revision.md) | A data change has its own revision | approved |
| [000072](style/backend/database/000072_immutable-records.md) | Five record types are immutable | approved |
| [000625](style/backend/database/000625_upgrade-path-test.md) | CI runs the new migrations on the schema of the last release | approved |
| [000626](style/backend/database/000626_schema-equals-models.md) | A migrated database has the schema of the models | approved |
| [000090](style/backend/functional/000090_no-gather-on-session.md) | One AsyncSession is never used concurrently | approved |
| [000058](style/backend/python/000058_aware-datetimes.md) | Datetimes are timezone-aware | approved |
| [000059](style/backend/python/000059_server-side-rbac.md) | Permissions are checked on the server | approved |
| [000060](style/backend/python/000060_permission-not-role.md) | A gate names a permission, not a role | approved |
| [000061](style/backend/python/000061_strict-types.md) | Inputs are strictly typed | approved |
| [000062](style/backend/python/000062_docstrings.md) | Docstrings instead of comments | removed |
| [000063](style/backend/python/000063_no-eval.md) | No eval | approved |
| [000064](style/backend/python/000064_resolve-names.md) | Names are resolved on the server | replaced |
| [000065](style/backend/python/000065_merge-columns.md) | A principal column is known to the account merge | approved |
| [000066](style/backend/python/000066_public-routes.md) | Public endpoints are a fixed list | replaced |
| [000473](style/backend/python/000473_no-role-check.md) | A permission check never reads principal.roles | replaced |
| [000474](style/backend/python/000474_services-do-not-commit.md) | Service functions do not commit | approved |
| [000640](style/backend/python/000640_service-commit-ratchet.md) | A CI ratchet lowers the commits in services | approved |
| [000643](style/backend/python/000643_module-layers.md) | A backend module imports only from its layer and from lower layers | approved |
| [000644](style/backend/python/000644_shared-imports-no-module.md) | The shared code imports no module | approved |
| [000645](style/backend/python/000645_model-in-subject-module.md) | A model is in the module of its subject | approved |
| [000646](style/backend/python/000646_import-exception-ratchet.md) | A CI ratchet lowers the accepted import violations | replaced |
| [000648](style/backend/python/000648_notifications-mail-engine-only.md) | The module notifications holds the mail engine only | approved |
| [000649](style/backend/python/000649_auth-audit-no-upward-import.md) | The modules auth and audit import no higher module | approved |
| [000651](style/backend/python/000651_no-import-exception.md) | The import contract has no exception | approved |
| [000652](style/backend/python/000652_meeting-core-module.md) | The meeting core is in the module meetings | approved |
| [002818](style/backend/python/002818_one-host-allowlist.md) | A host allowlist has one check | approved |
| [003174](style/backend/python/003174_frozen-data-types.md) | A Python data type is a frozen dataclass or a frozen Pydantic model | approved |
| [003175](style/backend/python/003175_tests-folders.md) | The Python tests are in backend/tests and in the tests package of the MCP server | approved |
| [003176](style/backend/python/003176_basedpyright-standard.md) | basedpyright checks in the standard mode | approved |
| [000679](style/docs/uml/000679_uml-folder.md) | The UML views of the app are structure specs in specs/structures | approved |
| [000680](style/docs/uml/000680_uml-generated.md) | A script writes the generated parts of the UML structure specs, and CI checks that they are current | approved |
| [000681](style/docs/uml/000681_uml-components.md) | The layer specs show the backend modules, their layers and their imports | approved |
| [000682](style/docs/uml/000682_uml-classes.md) | The model specs show every database model and its relations, one spec for each module | approved |
| [000683](style/docs/uml/000683_uml-deployment.md) | The stack spec shows the services of the compose stack | approved |
| [000684](style/docs/uml/000684_uml-states.md) | A state spec is written by hand and has the states of its check constraint | approved |
| [000073](style/frontend/angular/000073_i18n-parity.md) | Every UI text is in both catalogs | approved |
| [000396](style/frontend/angular/000396_route-guards.md) | A route guard is only for the UX | approved |
| [000397](style/frontend/angular/000397_gremium-checks.md) | Team rights come from the team API | approved |
| [000398](style/frontend/angular/000398_mock-dev-only.md) | The mock API runs only in dev builds | approved |
| [000526](style/frontend/angular/000526_use-shared-parts.md) | A view uses the shared components | approved |
| [000639](style/frontend/angular/000639_admin-folder-is-route.md) | The folder of an admin page has the name of its route | approved |
| [003279](style/frontend/angular/003279_admin-load-state.md) | An admin page shows its load states through app-load-state | approved |
| [003429](style/frontend/angular/003429_lookup-everywhere.md) | Each search for a record in a form uses the lookup field of the kit | approved |
| [000091](style/frontend/functional/000091_signal-update.md) | A signal update returns a new value | approved |
| [000438](style/frontend/functional/000438_eslint-functional.md) | eslint-plugin-functional warns on mutation | approved |
| [000039](style/shared/api/000039_same-names.md) | Field names are the same in frontend and backend | approved |
| [000040](style/shared/api/000040_camelcase-base-model.md) | Schemas use the shared camelCase base model | approved |
| [000041](style/shared/api/000041_one-source.md) | Shared data has one source | approved |
| [000042](style/shared/api/000042_problem-json.md) | Every error is problem+json | approved |
| [000468](style/shared/api/000468_specific-conflict-code.md) | A conflict names a specific code | approved |
| [000475](style/shared/api/000475_oauth-error-shape.md) | The OAuth token endpoint uses the RFC 6749 error shape | approved |
| [000591](style/shared/api/000591_english-urls.md) | Every URL is in English | approved |
| [000843](style/shared/api/000843_unstorable-text.md) | A text that the database cannot store answers 422 | approved |
| [000081](style/shared/functional/000081_body-shape.md) | A function body has one shape | removed |
| [000082](style/shared/functional/000082_readability-limit.md) | Readability limits the single expression | removed |
| [000083](style/shared/functional/000083_bind-once.md) | A local is bound once | removed |
| [000084](style/shared/functional/000084_no-mutation.md) | A value is not mutated | removed |
| [000085](style/shared/functional/000085_comprehensions.md) | Comprehensions instead of loops | removed |
| [000086](style/shared/functional/000086_exhaustive-match.md) | A branch on one value is an exhaustive match | removed |
| [000087](style/shared/functional/000087_frozen-data.md) | Data types are frozen by default | approved |
| [000088](style/shared/functional/000088_effects-at-edge.md) | Effects stay at the edge | approved |
| [000089](style/shared/functional/000089_exceptions.md) | The exceptions are named | removed |
| [000437](style/shared/functional/000437_functional-ratchet.md) | A CI ratchet keeps the functional style from getting worse | approved |
| [000043](style/shared/git/000043_mcp-version.md) | The MCP version rises with the tool set | approved |
| [000057](style/shared/git/000057_release-notes.md) | Release notes list migrations and steps | approved |
| [000390](style/shared/git/000390_typst-pin.md) | The typst version is pinned in two places | removed |
| [000434](style/shared/git/000434_environments.md) | Dev follows development, production follows tags | approved |
| [000477](style/shared/git/000477_readme-links-git-specs.md) | The README links to the git specs | approved |
| [003702](style/shared/naming/003702_no-gremium-name.md) | No name in the code, the API, the database or the UI says Gremium or committee | approved |
| [000044](style/shared/testing/000044_test-first.md) | A change comes with its tests | approved |
| [000045](style/shared/testing/000045_coverage-gates.md) | Coverage gates hold | approved |
| [000046](style/shared/testing/000046_critical-modules.md) | Critical modules have full branch coverage | approved |
| [000047](style/shared/testing/000047_own-test-keys.md) | An integration test uses its own keys | approved |
| [000048](style/shared/testing/000048_run-integration.md) | CI runs the full suites | approved |
| [000049](style/shared/testing/000049_check-pixels.md) | A visual bug is checked on pixels | approved |
| [000050](style/shared/testing/000050_mockups-from-real-app.md) | UI mockups come from the real app | approved |
| [000223](style/shared/testing/000223_test-refers-to-rule.md) | A test refers back to its rule | approved |
| [000476](style/shared/testing/000476_fake-principal.md) | Test doubles of Principal model the admin bypass | approved |
| [000641](style/shared/testing/000641_query-test-on-postgres.md) | A test of a database query runs on Postgres | approved |
| [000642](style/shared/testing/000642_session-fake-ratchet.md) | A CI ratchet lowers the fake sessions in tests | approved |
| [001240](style/shared/testing/001240_changed-parts.md) | CI runs only the jobs of the changed parts | approved |
| [001241](style/shared/testing/001241_green-base.md) | The base of a change is the newest green CI run before it | approved |
| [001242](style/shared/testing/001242_full-runs.md) | Main, a manual run and a change of the CI run every job | approved |
| [001243](style/shared/testing/001243_part-table.md) | A part also runs for a change of a file that it reads | approved |
| [001244](style/shared/testing/001244_gate-job.md) | One gate job sums up the CI run | approved |
| [000067](style/shared/tooling/000067_nix-dev-shell.md) | Commands run in the Nix dev shell | approved |
| [000015](style/specs/content/000015_only-the-rule.md) | A spec contains only the rule | removed |
| [000016](style/specs/content/000016_one-thing.md) | One rule controls one thing | removed |
| [000017](style/specs/content/000017_examinable.md) | A rule can be examined | removed |
| [000018](style/specs/content/000018_must-and-must-not.md) | The rule text uses must and must not | removed |
| [000019](style/specs/content/000019_reason.md) | A rule gives its reason | removed |
| [000020](style/specs/content/000020_test.md) | A rule names its test | removed |
| [000021](style/specs/content/000021_current-rule.md) | A spec states the current rule | removed |
| [000022](style/specs/content/000022_ste.md) | A spec is written in ASD-STE100 | removed |
| [000023](style/specs/content/000023_product-terms.md) | Product terms stay as the UI shows them | removed |
| [000001](style/specs/format/000001_copy-the-template.md) | A new spec starts as a copy of the template | removed |
| [000002](style/specs/format/000002_front-matter.md) | A spec starts with a YAML front matter | removed |
| [000003](style/specs/format/000003_status.md) | The status shows the approval | removed |
| [000004](style/specs/format/000004_one-rule-per-file.md) | One file holds one rule | removed |
| [000005](style/specs/format/000005_rule-id.md) | The rule ID has kind, path and number | removed |
| [000006](style/specs/format/000006_unique-number.md) | The number is the identity of a rule | removed |
| [000007](style/specs/format/000007_moved-rule.md) | A moved rule keeps its number | removed |
| [000008](style/specs/format/000008_labels.md) | Labels in a rule are fixed | removed |
| [000032](style/specs/format/000032_section-sign-reference.md) | Code refers to a rule with the § sign | removed |
| [000033](style/specs/format/000033_file-name.md) | The file name is number and name | removed |
| [000957](style/specs/protocols/000957_whole-format.md) | A protocol spec describes one whole format | removed |
| [000958](style/specs/protocols/000958_schema-file.md) | A JSON format has a JSON Schema file beside its spec | removed |
| [000959](style/specs/protocols/000959_checked-example.md) | The example of a JSON format matches its schema | removed |
| [000960](style/specs/protocols/000960_breaking-change.md) | A breaking change of a format is a new protocol spec | removed |
| [000961](style/specs/protocols/000961_code-against-schema.md) | A test checks the output of the code against the schema | removed |
| [000962](style/specs/protocols/000962_protocols-key.md) | A rule names the formats that it uses | removed |
| [000009](style/specs/structure/000009_precedence.md) | A spec wins over other guidance | removed |
| [000010](style/specs/structure/000010_tree.md) | The tree sorts by kind, then by area and topic | removed |
| [000011](style/specs/structure/000011_folder-names.md) | Folder names are lower case kebab case | removed |
| [000012](style/specs/structure/000012_one-place.md) | A rule is written in one place | removed |
| [000013](style/specs/structure/000013_index.md) | The index lists every rule | removed |
| [000014](style/specs/structure/000014_change-process.md) | A change goes through a pull request | removed |
| [000226](style/specs/structure/000226_spec-first.md) | A change request starts as a spec | removed |
| [003177](structures/backend/layers/003177_layers.md) | The backend modules are in seven layers | approved |
| [003178](structures/backend/layers/003178_layer-1.md) | The modules of layer 1 and their imports | approved |
| [003179](structures/backend/layers/003179_layer-2.md) | The modules of layer 2 and their imports | approved |
| [003180](structures/backend/layers/003180_layer-3.md) | The modules of layer 3 and their imports | approved |
| [003181](structures/backend/layers/003181_layer-4.md) | The modules of layer 4 and their imports | approved |
| [003182](structures/backend/layers/003182_layer-5.md) | The modules of layer 5 and their imports | draft |
| [003183](structures/backend/layers/003183_layer-6.md) | The modules of layer 6 and their imports | approved |
| [003184](structures/backend/layers/003184_layer-7.md) | The modules of layer 7 and their imports | approved |
| [003592](structures/backend/layers/003592_layer-8.md) | The modules of layer 8 and their imports | draft |
| [003217](structures/backend/lifecycles/003217_backup-status.md) | A backup moves from pending to done or failed | approved |
| [003218](structures/backend/lifecycles/003218_meeting-status.md) | A meeting moves from planned to live to closed | approved |
| [003219](structures/backend/lifecycles/003219_meeting-guest-status.md) | A guest of a public meeting waits, is admitted, rejected or removed, or leaves | approved |
| [003220](structures/backend/lifecycles/003220_protocol-status.md) | A protocol moves from draft through rendering to final | approved |
| [003221](structures/backend/lifecycles/003221_vote-status.md) | A vote moves from draft to open to closed, or is cancelled | approved |
| [003185](structures/backend/models/003185_models-activity.md) | The database models of the module activity | approved |
| [003186](structures/backend/models/003186_models-application-types.md) | The database models of the module application_types | approved |
| [003187](structures/backend/models/003187_models-applications.md) | The database models of the module applications | approved |
| [003188](structures/backend/models/003188_models-audit.md) | The database models of the module audit | approved |
| [003189](structures/backend/models/003189_models-auth.md) | The database models of the module auth | approved |
| [003190](structures/backend/models/003190_models-backup.md) | The database models of the module backup | approved |
| [003191](structures/backend/models/003191_models-budget.md) | The database models of the module budget | approved |
| [003192](structures/backend/models/003192_models-calendar.md) | The database models of the module calendar | approved |
| [003193](structures/backend/models/003193_models-config-revision.md) | The database models of the module config_revision | approved |
| [003194](structures/backend/models/003194_models-delegations.md) | The database models of the module delegations | approved |
| [003195](structures/backend/models/003195_models-events.md) | The database models of the module events | approved |
| [003196](structures/backend/models/003196_models-files.md) | The database models of the module files | approved |
| [003197](structures/backend/models/003197_models-flow.md) | The database models of the module flow | approved |
| [003198](structures/backend/models/003198_models-forms.md) | The database models of the module forms | approved |
| [003199](structures/backend/models/003199_models-gremien.md) | The database models of the module gremien | removed |
| [003200](structures/backend/models/003200_models-media.md) | The database models of the module media | approved |
| [003201](structures/backend/models/003201_models-meetings.md) | The database models of the module meetings | approved |
| [003202](structures/backend/models/003202_models-mollie.md) | The database models of the module mollie | approved |
| [003203](structures/backend/models/003203_models-notifications.md) | The database models of the module notifications | approved |
| [003204](structures/backend/models/003204_models-orders.md) | The database models of the module orders | approved |
| [003205](structures/backend/models/003205_models-paperless.md) | The database models of the module paperless | approved |
| [003206](structures/backend/models/003206_models-pretix.md) | The database models of the module pretix | approved |
| [003207](structures/backend/models/003207_models-privacy.md) | The database models of the module privacy | approved |
| [003208](structures/backend/models/003208_models-site-config.md) | The database models of the module site_config | approved |
| [003209](structures/backend/models/003209_models-statuses.md) | The database models of the module statuses | approved |
| [003210](structures/backend/models/003210_models-teams.md) | The database models of the module teams | draft |
| [003211](structures/backend/models/003211_models-tickets.md) | The database models of the module tickets | removed |
| [003212](structures/backend/models/003212_models-todos.md) | The database models of the module todos | approved |
| [003213](structures/backend/models/003213_models-translations.md) | The database models of the module translations | approved |
| [003214](structures/backend/models/003214_models-voting.md) | The database models of the module voting | approved |
| [003215](structures/backend/models/003215_models-webhooks.md) | The database models of the module webhooks | approved |
| [003245](structures/backend/models/003245_models-event-sales.md) | The database models of the module event_sales | approved |
| [003286](structures/backend/models/003286_models-nextcloud.md) | The database models of the module nextcloud | draft |
| [003319](structures/backend/models/003319_models-document-store.md) | The database models of the module document_store | approved |
| [003401](structures/backend/models/003401_models-web-links.md) | The database models of the module web_links | approved |
| [003803](structures/backend/models/003803_models-staff.md) | The database models of the module staff | approved |
| [003513](structures/backend/organisation/003513_models-organisation.md) | The planned model of teams, roles and memberships | draft |
| [003216](structures/deploy/stack/003216_compose-stack.md) | The services of the compose stack and their start order | approved |

## Upstream

The rules of different repositories that apply to this project (spec github.com/frederikbeimgraben/spezi:000049).

| ID | Title | Status |
| --- | --- | --- |
| [github.com/STUPA-MAKERS/ui-kit:000175](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000175_prod-data.md) | Production data changes only on request | approved |
| [github.com/STUPA-MAKERS/ui-kit:000426](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000426_ask-with-options.md) | Ask with options | approved |
| [github.com/STUPA-MAKERS/ui-kit:000427](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000427_report-bugs.md) | Report a possible bug | approved |
| [github.com/STUPA-MAKERS/ui-kit:000428](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000428_no-unasked-features.md) | Do not build what exists | approved |
| [github.com/STUPA-MAKERS/ui-kit:000429](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000429_mockup-remark.md) | A mockup remark does not change the ui-kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:000430](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000430_attach-mockups.md) | Mockup images go into the thread | approved |
| [github.com/STUPA-MAKERS/ui-kit:000431](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000431_plan-in-main.md) | Plan in the main session | approved |
| [github.com/STUPA-MAKERS/ui-kit:000432](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000432_no-main-checkout.md) | Do not touch the main checkout | approved |
| [github.com/STUPA-MAKERS/ui-kit:000433](.upstream/github.com/STUPA-MAKERS/ui-kit/agents/work/conduct/000433_no-imitation.md) | No page imitates an organization | approved |
| [github.com/STUPA-MAKERS/ui-kit:002210](.upstream/github.com/STUPA-MAKERS/ui-kit/conventions/specs/sharing/002210_what-lives-in-the-kit.md) | A spec about the look and the behaviour of the UI lives in the kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:002211](.upstream/github.com/STUPA-MAKERS/ui-kit/conventions/specs/sharing/002211_shared-numbers.md) | The kit and its apps share one number space | approved |
| [github.com/STUPA-MAKERS/ui-kit:000165](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/administration/admin/000165_admin-start.md) | Verwaltung keeps its frame widths | approved |
| [github.com/STUPA-MAKERS/ui-kit:001080](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/administration/files/001080_download-opens-viewer.md) | A download of a viewable file opens the file viewer | approved |
| [github.com/STUPA-MAKERS/ui-kit:002281](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/administration/files/002281_drop-zone.md) | A drop target accepts files by drag and drop | approved |
| [github.com/STUPA-MAKERS/ui-kit:003408](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/administration/files/003408_viewer-print-button.md) | The file viewer has a print button | approved |
| [github.com/STUPA-MAKERS/ui-kit:000131](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/applications/000131_comments-button.md) | Comments open from a header button | approved |
| [github.com/STUPA-MAKERS/ui-kit:001185](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/applications/001185_apply-step-spacing.md) | The blocks of step 1 have one even spacing | approved |
| [github.com/STUPA-MAKERS/ui-kit:001703](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/applications/001703_bulk-result.md) | The bulk result shows success or error per element | approved |
| [github.com/STUPA-MAKERS/ui-kit:002282](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/applications/002282_choice-step-groups.md) | A choice step shows its options by group with the group text | approved |
| [github.com/STUPA-MAKERS/ui-kit:002283](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/applications/002283_visibility-switch-labels.md) | The visibility switch of a composer takes its labels from inputs | approved |
| [github.com/STUPA-MAKERS/ui-kit:000137](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/flow/000137_flow-auto-layout.md) | The flow editor lays out automatically | approved |
| [github.com/STUPA-MAKERS/ui-kit:000283](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/applications/forms/000283_sections.md) | Section fields make wizard steps | approved |
| [github.com/STUPA-MAKERS/ui-kit:001277](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/activity/001277_activity-row.md) | An activity row names the item, the actor, the change and the time | approved |
| [github.com/STUPA-MAKERS/ui-kit:001425](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001425_graph-filters.md) | The graph has filters above the drawing | approved |
| [github.com/STUPA-MAKERS/ui-kit:001426](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001426_graph-builds-up.md) | The graph builds up node by node | approved |
| [github.com/STUPA-MAKERS/ui-kit:001427](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001427_graph-reduced-motion.md) | The graph does not move with reduced motion | approved |
| [github.com/STUPA-MAKERS/ui-kit:001428](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001428_graph-text-alternative.md) | The drawing has a text alternative | approved |
| [github.com/STUPA-MAKERS/ui-kit:001429](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001429_graph-node-press.md) | A press on a node shows the element and its neighbours | approved |
| [github.com/STUPA-MAKERS/ui-kit:001430](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001430_graph-node-look.md) | A node shows the icon and the colour of its kind | approved |
| [github.com/STUPA-MAKERS/ui-kit:001433](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/graph/001433_graph-node-drag.md) | A drag moves a node of the graph | approved |
| [github.com/STUPA-MAKERS/ui-kit:000148](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/todos/000148_move-sheet.md) | One move sheet | approved |
| [github.com/STUPA-MAKERS/ui-kit:001074](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/todos/001074_gremium-person-picker.md) | One search field picks groups and persons | approved |
| [github.com/STUPA-MAKERS/ui-kit:001380](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/todos/001380_move-sheet-select-rows.md) | The move sheet lists the columns as the select sheet does | approved |
| [github.com/STUPA-MAKERS/ui-kit:001967](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/collaboration/todos/001967_column-menu-corner.md) | The menu of a board column stands in its top right corner | approved |
| [github.com/STUPA-MAKERS/ui-kit:000146](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/finance/budget/000146_legend.md) | The budget legend matches the drawing | approved |
| [github.com/STUPA-MAKERS/ui-kit:001020](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/finance/budget/001020_plan-table-amounts-one-edge.md) | The amounts of a plan table end on one edge | approved |
| [github.com/STUPA-MAKERS/ui-kit:000726](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/calendar/000726_calendar-phone.md) | The Kalender on the phone is a list of days | approved |
| [github.com/STUPA-MAKERS/ui-kit:000728](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/calendar/000728_calendar-week-view.md) | The desktop Kalender has a week and a month view | approved |
| [github.com/STUPA-MAKERS/ui-kit:000744](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/calendar/000744_week-span-blocks.md) | A timed entry over several days is a block on each of its days in the week view | approved |
| [github.com/STUPA-MAKERS/ui-kit:000746](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/calendar/000746_week-whole-day.md) | The week view shows the whole day from 00:00 to 24:00 | approved |
| [github.com/STUPA-MAKERS/ui-kit:001771](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/calendar/001771_termin-button-in-tools-row.md) | The desktop Kalender has no visible title and its buttons end the tools row | approved |
| [github.com/STUPA-MAKERS/ui-kit:000100](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/000100_agenda-subtitle.md) | An agenda row has a subtitle only for an Antrag | approved |
| [github.com/STUPA-MAKERS/ui-kit:000101](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/000101_application-top-row.md) | A TOP with an Antrag shows the Antrag as its first row | approved |
| [github.com/STUPA-MAKERS/ui-kit:000607](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/000607_agenda-row-no-drag-handle.md) | An agenda row shows no drag handle | approved |
| [github.com/STUPA-MAKERS/ui-kit:001460](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/001460_votes-in-side-sheet.md) | The vote cards of an item are in a side sheet | approved |
| [github.com/STUPA-MAKERS/ui-kit:001461](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/001461_phone-open-vote-replaces-text.md) | On a phone an open vote takes the place of the text | approved |
| [github.com/STUPA-MAKERS/ui-kit:001800](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/001800_linked-items-in-side-sheet.md) | The linked rows of an item are in a side sheet | approved |
| [github.com/STUPA-MAKERS/ui-kit:001801](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/001801_attendance-edge-tab.md) | A tab at the end edge opens the attendance | approved |
| [github.com/STUPA-MAKERS/ui-kit:001802](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/001802_vote-sheet-head-add.md) | The vote sheet has its add button in the head and an empty state | approved |
| [github.com/STUPA-MAKERS/ui-kit:002284](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/meetings/002284_side-sheet-open-input.md) | A side sheet opens by itself on request | approved |
| [github.com/STUPA-MAKERS/ui-kit:000689](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/000689_blackout-internal.md) | Internal views show a marked segment as marked | approved |
| [github.com/STUPA-MAKERS/ui-kit:000690](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/000690_blackout-format-bar.md) | The format bar marks a segment for blackout | approved |
| [github.com/STUPA-MAKERS/ui-kit:000863](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/000863_pdf-file-badge.md) | An embedded PDF shows as a file badge | approved |
| [github.com/STUPA-MAKERS/ui-kit:000873](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/000873_time-note-tool.md) | A toolbar tool inserts a time note | approved |
| [github.com/STUPA-MAKERS/ui-kit:000969](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/000969_blackout-known-names.md) | The editor blacks out a known name after it is typed | approved |
| [github.com/STUPA-MAKERS/ui-kit:001304](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/001304_protocol-in-meeting-head.md) | The protocol state and its actions sit in the meeting head | approved |
| [github.com/STUPA-MAKERS/ui-kit:002769](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/002769_editor-slash-menu.md) | A slash at the start of a word opens the command menu of the editor | approved |
| [github.com/STUPA-MAKERS/ui-kit:002770](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/002770_editor-slash-menu-keys.md) | The command menu filters, runs and closes with the keyboard | approved |
| [github.com/STUPA-MAKERS/ui-kit:002771](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/protocols/002771_protocol-text-slash-commands.md) | The protocol text offers its inserts as slash commands | approved |
| [github.com/STUPA-MAKERS/ui-kit:001006](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/voting/001006_vote-card-states-result-once.md) | The vote card states the result once | approved |
| [github.com/STUPA-MAKERS/ui-kit:001007](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/voting/001007_vote-card-one-action.md) | The vote card has one main action and a menu | approved |
| [github.com/STUPA-MAKERS/ui-kit:002070](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/meetings/voting/002070_vote-card-opaque-on-glass.md) | A vote card on a glass sheet is opaque in the light theme | approved |
| [github.com/STUPA-MAKERS/ui-kit:000688](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/public/public-pages/000688_blackout-bar-width.md) | A black bar has one fixed width and the text colour | approved |
| [github.com/STUPA-MAKERS/ui-kit:002285](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/functional/public/public-pages/002285_blackout-bar.md) | A blackout block shows as one bar on screen | approved |
| [github.com/STUPA-MAKERS/ui-kit:000490](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/conformance/000490_wcag-22-aa.md) | Every view meets WCAG 2.2 level AA | approved |
| [github.com/STUPA-MAKERS/ui-kit:000491](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/conformance/000491_axe-every-route.md) | Every route passes an axe check in both themes | approved |
| [github.com/STUPA-MAKERS/ui-kit:000492](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/conformance/000492_template-lint.md) | The template lint has the accessibility rules | approved |
| [github.com/STUPA-MAKERS/ui-kit:000493](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/conformance/000493_axe-unit-per-component.md) | Every shared component has a jest-axe test | approved |
| [github.com/STUPA-MAKERS/ui-kit:000217](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000217_keyboard-and-labels.md) | Controls are reachable by keyboard and named | approved |
| [github.com/STUPA-MAKERS/ui-kit:000218](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000218_themes.md) | Light and dark themes are both supported | approved |
| [github.com/STUPA-MAKERS/ui-kit:000219](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000219_reduced-motion.md) | Motion follows the reduced motion setting | approved |
| [github.com/STUPA-MAKERS/ui-kit:000508](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000508_focus-ring.md) | The focus ring is 2 px and has a contrast of 3:1 | approved |
| [github.com/STUPA-MAKERS/ui-kit:000509](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000509_focus-not-hidden.md) | Sticky bars do not hide the focus | approved |
| [github.com/STUPA-MAKERS/ui-kit:000510](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000510_skip-link.md) | A skip link goes to the main content | approved |
| [github.com/STUPA-MAKERS/ui-kit:000511](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000511_page-title.md) | Each page has its own title | approved |
| [github.com/STUPA-MAKERS/ui-kit:000512](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000512_focus-after-navigation.md) | Focus goes to the heading after navigation | approved |
| [github.com/STUPA-MAKERS/ui-kit:000513](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000513_dialog-focus.md) | A dialog keeps the focus inside | approved |
| [github.com/STUPA-MAKERS/ui-kit:000514](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000514_gesture-alternative.md) | Each gesture has a single tap alternative | approved |
| [github.com/STUPA-MAKERS/ui-kit:000515](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000515_drag-alternative.md) | Each drag has an alternative without a drag | approved |
| [github.com/STUPA-MAKERS/ui-kit:000516](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000516_target-size.md) | A target is at least 24 by 24 px | approved |
| [github.com/STUPA-MAKERS/ui-kit:000517](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000517_status-announced.md) | A status message is announced | approved |
| [github.com/STUPA-MAKERS/ui-kit:000518](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000518_live-vote-announced.md) | The live vote announces its changes | approved |
| [github.com/STUPA-MAKERS/ui-kit:000519](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000519_form-errors.md) | A form error is a text next to the field | approved |
| [github.com/STUPA-MAKERS/ui-kit:000520](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/interaction/000520_landmarks-headings.md) | Each page has landmarks and one h1 | approved |
| [github.com/STUPA-MAKERS/ui-kit:000522](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/language/000522_page-language.md) | The page language follows the UI language | approved |
| [github.com/STUPA-MAKERS/ui-kit:000523](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/language/000523_content-language.md) | Content in a different language has its lang | approved |
| [github.com/STUPA-MAKERS/ui-kit:000499](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000499_text-contrast.md) | Text has a contrast of 4.5:1 | approved |
| [github.com/STUPA-MAKERS/ui-kit:000500](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000500_non-text-contrast.md) | Control edges and icons have a contrast of 3:1 | approved |
| [github.com/STUPA-MAKERS/ui-kit:000502](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000502_colour-not-alone.md) | Colour is not the only sign of a state | approved |
| [github.com/STUPA-MAKERS/ui-kit:000503](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000503_reflow-320.md) | Every view works at a width of 320 px | approved |
| [github.com/STUPA-MAKERS/ui-kit:000504](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000504_text-spacing.md) | User text spacing does not cut text | approved |
| [github.com/STUPA-MAKERS/ui-kit:000506](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000506_image-alt.md) | A Markdown image has an alternative text | approved |
| [github.com/STUPA-MAKERS/ui-kit:000507](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/000507_chart-text.md) | A chart has a text alternative | approved |
| [github.com/STUPA-MAKERS/ui-kit:002286](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/perception/002286_accent-clamp.md) | The accent check keeps the contrast | approved |
| [github.com/STUPA-MAKERS/ui-kit:000593](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000593_display-settings-in-accessibility-menu.md) | The accessibility menu holds the display settings | approved |
| [github.com/STUPA-MAKERS/ui-kit:000594](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000594_setting-overrides-system.md) | A display setting overrides the system setting | approved |
| [github.com/STUPA-MAKERS/ui-kit:000595](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000595_more-contrast.md) | More contrast raises the contrast of text and borders | approved |
| [github.com/STUPA-MAKERS/ui-kit:000596](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000596_less-transparency.md) | Less transparency makes the glass surfaces opaque | approved |
| [github.com/STUPA-MAKERS/ui-kit:000598](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000598_highlight-fields.md) | Very high contrast highlights the fields black on yellow | approved |
| [github.com/STUPA-MAKERS/ui-kit:000605](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000605_very-high-contrast.md) | Very high contrast shows the app in four colours | approved |
| [github.com/STUPA-MAKERS/ui-kit:000606](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000606_very-high-contrast-includes-settings.md) | Very high contrast includes the other display settings | approved |
| [github.com/STUPA-MAKERS/ui-kit:000608](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000608_display-reset-in-head-row.md) | The display reset lines up with the heading and the switches | approved |
| [github.com/STUPA-MAKERS/ui-kit:000614](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000614_yellow-means-press.md) | In very high contrast, yellow shows what a person can press | approved |
| [github.com/STUPA-MAKERS/ui-kit:000615](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000615_chosen-is-yellow-fill.md) | In very high contrast, the chosen control of a choice is yellow filled | approved |
| [github.com/STUPA-MAKERS/ui-kit:000616](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000616_navigation-yellow-text.md) | In very high contrast, the navigation has yellow text and yellow icons | approved |
| [github.com/STUPA-MAKERS/ui-kit:000617](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000617_menus-black-yellow-rows.md) | In very high contrast, every menu is black with yellow rows | approved |
| [github.com/STUPA-MAKERS/ui-kit:000618](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000618_choice-cards-keep-circle.md) | In very high contrast, a choice card has a yellow edge and a yellow circle | approved |
| [github.com/STUPA-MAKERS/ui-kit:000619](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000619_row-title-yellow.md) | In very high contrast, a row that opens something has a yellow title | approved |
| [github.com/STUPA-MAKERS/ui-kit:000620](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000620_switch-off-edge-on-fill.md) | In very high contrast, a switch, a checkbox and a radio button are filled only when on | approved |
| [github.com/STUPA-MAKERS/ui-kit:000621](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000621_black-on-yellow-fill.md) | In very high contrast, everything on a yellow fill is black | approved |
| [github.com/STUPA-MAKERS/ui-kit:000622](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000622_no-ring-on-script-focus.md) | A heading that a script focuses shows no focus ring | approved |
| [github.com/STUPA-MAKERS/ui-kit:000623](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000623_scripts-read-motion-setting.md) | A script reads the motion setting, not the system | approved |
| [github.com/STUPA-MAKERS/ui-kit:000647](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000647_accessibility-menu.md) | Accessibility has its own menu | approved |
| [github.com/STUPA-MAKERS/ui-kit:000739](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/000739_copy-box-yellow-fill.md) | In very high contrast, a box with a text to copy is a yellow fill | approved |
| [github.com/STUPA-MAKERS/ui-kit:001352](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/001352_very-high-contrast-button-group.md) | In very high contrast, a head group is yellow with black gaps | approved |
| [github.com/STUPA-MAKERS/ui-kit:001980](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/001980_very-high-contrast-tab-bar.md) | In very high contrast, a tab bar is one group with a yellow bar under the open tab | approved |
| [github.com/STUPA-MAKERS/ui-kit:003020](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/settings/003020_disabled-switch-shows-state.md) | A disabled switch still shows whether it is on | approved |
| [github.com/STUPA-MAKERS/ui-kit:002287](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/accessibility/statement/002287_statement-link-slot.md) | The accessibility menu links to the accessibility statement | approved |
| [github.com/STUPA-MAKERS/ui-kit:000220](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/000220_zoom.md) | Zoom is blocked only in the installed app | approved |
| [github.com/STUPA-MAKERS/ui-kit:000221](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/000221_android-nav-bar.md) | The Android navigation bar has the manifest colour | approved |
| [github.com/STUPA-MAKERS/ui-kit:000411](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/000411_status-bar-theme.md) | The status bar follows the theme | approved |
| [github.com/STUPA-MAKERS/ui-kit:000578](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/000578_server-unreachable-bar.md) | The offline bar shows when the server is unreachable | approved |
| [github.com/STUPA-MAKERS/ui-kit:000579](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/000579_reload-after-unreachable.md) | An unreachable server shows no error toast, and the page loads again | approved |
| [github.com/STUPA-MAKERS/ui-kit:002151](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/002151_reload-on-new-version.md) | A new app version reloads the app at once | approved |
| [github.com/STUPA-MAKERS/ui-kit:002152](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/002152_reload-loop-guard.md) | The app reloads at most twice for the same server version | approved |
| [github.com/STUPA-MAKERS/ui-kit:002153](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/compatibility/pwa/002153_offline-bar.md) | The app shows the offline bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:000189](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/performance/loading/000189_load-bar.md) | The load bar shows only for slow foreground reads | approved |
| [github.com/STUPA-MAKERS/ui-kit:000191](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/performance/loading/000191_search-as-you-type.md) | Search runs as you type | approved |
| [github.com/STUPA-MAKERS/ui-kit:000893](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/performance/loading/000893_skeleton-shape.md) | A skeleton has the shape of the loaded page | approved |
| [github.com/STUPA-MAKERS/ui-kit:002288](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/performance/loading/002288_skeleton-until-images.md) | A list with images keeps its skeleton until the images have loaded | approved |
| [github.com/STUPA-MAKERS/ui-kit:002289](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/performance/loading/002289_row-intent.md) | A list reports a sign of intent for a row | approved |
| [github.com/STUPA-MAKERS/ui-kit:000203](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000203_app-popover.md) | Every dropdown uses the app popover | approved |
| [github.com/STUPA-MAKERS/ui-kit:000204](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000204_whole-control.md) | The whole control is clickable | approved |
| [github.com/STUPA-MAKERS/ui-kit:000205](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000205_empty-state.md) | Empty states use one component | approved |
| [github.com/STUPA-MAKERS/ui-kit:000206](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000206_no-helper-texts.md) | The UI has no helper texts | approved |
| [github.com/STUPA-MAKERS/ui-kit:000208](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000208_separators.md) | A separator stands only between two items | approved |
| [github.com/STUPA-MAKERS/ui-kit:000209](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000209_no-cut-urls.md) | URLs, IBANs and e-mail addresses are never cut | approved |
| [github.com/STUPA-MAKERS/ui-kit:000211](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000211_swipe-and-select.md) | A swipe never deletes | approved |
| [github.com/STUPA-MAKERS/ui-kit:000212](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000212_tooltips.md) | A tooltip shows only for cut text | approved |
| [github.com/STUPA-MAKERS/ui-kit:000213](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000213_segments.md) | Segments have equal width | approved |
| [github.com/STUPA-MAKERS/ui-kit:000214](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000214_pill-icon.md) | A leading icon is centred on the end cap | approved |
| [github.com/STUPA-MAKERS/ui-kit:000399](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000399_design-basics.md) | The design has one accent and plain status text | approved |
| [github.com/STUPA-MAKERS/ui-kit:000400](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000400_danger-button.md) | A destructive action is an outlined red button | approved |
| [github.com/STUPA-MAKERS/ui-kit:000401](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000401_error-toast.md) | Errors show as a toast | approved |
| [github.com/STUPA-MAKERS/ui-kit:000410](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000410_tap-tint.md) | A tap tints the whole tile | approved |
| [github.com/STUPA-MAKERS/ui-kit:000416](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000416_empty-chart.md) | An empty chart is a grey skeleton | approved |
| [github.com/STUPA-MAKERS/ui-kit:000529](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000529_menu-row-tile.md) | A menu row is an inset rounded tile | approved |
| [github.com/STUPA-MAKERS/ui-kit:000560](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000560_no-counts-in-headings-and-selectors.md) | Headings and selectors show no counts | approved |
| [github.com/STUPA-MAKERS/ui-kit:000561](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000561_segment-pill.md) | A segmented control is a pill track | approved |
| [github.com/STUPA-MAKERS/ui-kit:000562](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000562_phone-toast-top.md) | A toast shows at the top of a phone and at the bottom end of a wide screen | approved |
| [github.com/STUPA-MAKERS/ui-kit:000564](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000564_phone-toast-close.md) | A toast closes by a swipe, by its close button or by its time | approved |
| [github.com/STUPA-MAKERS/ui-kit:000565](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000565_phone-toast-card.md) | A toast is a tinted glass card | approved |
| [github.com/STUPA-MAKERS/ui-kit:000570](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000570_avatar-stack-cover.md) | An avatar in a stack covers the one before it | approved |
| [github.com/STUPA-MAKERS/ui-kit:000576](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000576_load-error-toast.md) | A load error shows as a toast with a retry action | approved |
| [github.com/STUPA-MAKERS/ui-kit:000581](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000581_card-add-buttons-dashed.md) | The add buttons of a card look like its chips with a dashed border | approved |
| [github.com/STUPA-MAKERS/ui-kit:000582](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000582_empty-linked-section.md) | An empty "Verknüpft" section shows an empty state | approved |
| [github.com/STUPA-MAKERS/ui-kit:000603](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000603_one-centre-line-in-controls.md) | Text, icons and counts of a control share one centre line | approved |
| [github.com/STUPA-MAKERS/ui-kit:000604](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000604_count-plate-in-button.md) | A count in a button is the count plate of the kit button | approved |
| [github.com/STUPA-MAKERS/ui-kit:000631](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000631_settings-row.md) | A settings row is a row of a row group, 56 px high | approved |
| [github.com/STUPA-MAKERS/ui-kit:000633](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000633_note-is-data-state.md) | A note shows a state of the data, not a failed request | approved |
| [github.com/STUPA-MAKERS/ui-kit:000661](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000661_list-search-names-the-count.md) | The search field of a list names the count | approved |
| [github.com/STUPA-MAKERS/ui-kit:000662](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000662_no-shown-of-total-counter.md) | A list shows no "X von Y" counter | approved |
| [github.com/STUPA-MAKERS/ui-kit:000663](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000663_filter-chip-label.md) | A filter chip shows its name, then name and value | approved |
| [github.com/STUPA-MAKERS/ui-kit:000665](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000665_empty-detail-pane-text.md) | The empty detail pane says "Kein … geöffnet" | approved |
| [github.com/STUPA-MAKERS/ui-kit:000666](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000666_create-wording.md) | A create form has the name of its button | approved |
| [github.com/STUPA-MAKERS/ui-kit:000667](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000667_status-filter-is-a-chip.md) | A list filters the status with a chip | approved |
| [github.com/STUPA-MAKERS/ui-kit:000669](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000669_linked-section-icon-actions.md) | The actions of a "Verknüpft" section are icon buttons | approved |
| [github.com/STUPA-MAKERS/ui-kit:000671](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000671_one-place-per-action.md) | A view shows an action in one place | approved |
| [github.com/STUPA-MAKERS/ui-kit:000675](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000675_phone-row-end.md) | A phone list row ends with a menu or with nothing | approved |
| [github.com/STUPA-MAKERS/ui-kit:000678](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000678_live-connection-lost-toast.md) | A lost live connection shows as a toast | approved |
| [github.com/STUPA-MAKERS/ui-kit:000700](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000700_date-field-relative-shortcut.md) | A date field takes a shortcut relative to today | approved |
| [github.com/STUPA-MAKERS/ui-kit:000701](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000701_date-shortcut-resolves-on-commit.md) | A date shortcut becomes the date when the field commits | approved |
| [github.com/STUPA-MAKERS/ui-kit:000702](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000702_date-shortcut-month-end.md) | A month or year shortcut stops at the end of the month | approved |
| [github.com/STUPA-MAKERS/ui-kit:000741](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/000741_load-more-button.md) | A button that loads more rows of a list is centred with a chevron | approved |
| [github.com/STUPA-MAKERS/ui-kit:001082](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001082_open-label.md) | A button that opens a file says Öffnen | approved |
| [github.com/STUPA-MAKERS/ui-kit:001305](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001305_head-status-chip.md) | The status in the head of a page is a chip | approved |
| [github.com/STUPA-MAKERS/ui-kit:001306](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001306_head-meta-chips.md) | The meta line in the head of a detail is a list of chips | approved |
| [github.com/STUPA-MAKERS/ui-kit:001314](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001314_press-ripple.md) | A press shows a ripple | approved |
| [github.com/STUPA-MAKERS/ui-kit:001315](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001315_segment-ripple.md) | A pressed segment ripples only inside its segment | approved |
| [github.com/STUPA-MAKERS/ui-kit:001330](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001330_search-palette-concentric-corner.md) | The search window has a corner concentric with its search bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:001350](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001350_head-actions-button-group.md) | The buttons of a head form one connected button group | approved |
| [github.com/STUPA-MAKERS/ui-kit:001351](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001351_selected-group-button.md) | A selected button of a group is filled and fully round | approved |
| [github.com/STUPA-MAKERS/ui-kit:001353](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001353_confirm-row-button-group.md) | The buttons of a dialog footer form a button group with a filled main action | approved |
| [github.com/STUPA-MAKERS/ui-kit:001354](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001354_every-button-in-a-group.md) | Every button of the app stands in a button group | approved |
| [github.com/STUPA-MAKERS/ui-kit:001355](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001355_selection-bar-grey-inset.md) | The selection bar in a list is a grey surface with an inset around its actions | approved |
| [github.com/STUPA-MAKERS/ui-kit:001356](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001356_public-header-button-group.md) | The buttons of the public header are one button group | approved |
| [github.com/STUPA-MAKERS/ui-kit:001360](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001360_empty-list-face.md) | An empty list shows a face in a ring of dots | approved |
| [github.com/STUPA-MAKERS/ui-kit:001361](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001361_empty-state-face-motion.md) | The face of an empty state moves until motion is reduced | approved |
| [github.com/STUPA-MAKERS/ui-kit:001362](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001362_empty-state-face-very-high-contrast.md) | The face of an empty state is white in very high contrast | approved |
| [github.com/STUPA-MAKERS/ui-kit:001363](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001363_empty-state-no-reset.md) | An empty state has no reset button | approved |
| [github.com/STUPA-MAKERS/ui-kit:001364](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001364_empty-state-icon-by-context.md) | The icon of an empty state names what is missing | approved |
| [github.com/STUPA-MAKERS/ui-kit:001790](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001790_pick-dialog-select-rows.md) | A pick dialog lists its choices as the select sheet does | approved |
| [github.com/STUPA-MAKERS/ui-kit:001791](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001791_pick-dialog-empty-centred.md) | The empty state of a pick dialog is centred in the list area | approved |
| [github.com/STUPA-MAKERS/ui-kit:001803](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001803_empty-state-face-room-above.md) | The empty-state face has room above and below | approved |
| [github.com/STUPA-MAKERS/ui-kit:001810](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001810_long-press-selects-in-every-list.md) | A long press selects in every list with a multiple selection | approved |
| [github.com/STUPA-MAKERS/ui-kit:001811](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001811_every-multi-select-list-works-the-same.md) | Every list with a multiple selection works the same | approved |
| [github.com/STUPA-MAKERS/ui-kit:001812](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001812_list-head-order-and-more-menu.md) | A list head has one order and the export in the ⋮ menu | approved |
| [github.com/STUPA-MAKERS/ui-kit:001870](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001870_open-in-link-filters.md) | A link to a list page opens the list filtered to its source | approved |
| [github.com/STUPA-MAKERS/ui-kit:001875](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001875_open-in-link-text-button.md) | An open-in link is a text button | approved |
| [github.com/STUPA-MAKERS/ui-kit:001892](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001892_one-filter-chip-size.md) | Every filter chip has the one chip look | approved |
| [github.com/STUPA-MAKERS/ui-kit:001910](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001910_field-button-same-height.md) | A button beside a field is as high as the field | approved |
| [github.com/STUPA-MAKERS/ui-kit:001911](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001911_dialog-no-footer-close.md) | A dialog has no footer button that only closes it | approved |
| [github.com/STUPA-MAKERS/ui-kit:001920](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001920_row-menu-on-hover.md) | The ⋮ of a list row shows only for the row in use | approved |
| [github.com/STUPA-MAKERS/ui-kit:001960](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001960_confirm-row-one-height.md) | Every button of a confirm row is as high as a control | approved |
| [github.com/STUPA-MAKERS/ui-kit:001961](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001961_meta-line-component.md) | A meta line draws its dots from the kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:001962](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001962_row-chevron-component.md) | Every row arrow is app-row-chevron | approved |
| [github.com/STUPA-MAKERS/ui-kit:001963](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001963_error-text-component.md) | An error text in a dialog or a form comes from the kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:001964](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001964_no-uppercase-text.md) | No uppercase captions or subheadings | approved |
| [github.com/STUPA-MAKERS/ui-kit:001965](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001965_fact-list-component.md) | A list of facts comes from one kit component | approved |
| [github.com/STUPA-MAKERS/ui-kit:001977](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001977_link-picker-like-global-search.md) | The link picker looks like the global search | approved |
| [github.com/STUPA-MAKERS/ui-kit:001981](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/001981_no-open-in-row-menu.md) | The ⋮ of a list row has no "Öffnen" | approved |
| [github.com/STUPA-MAKERS/ui-kit:002012](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/002012_round-back-button.md) | Every back button of a head is a round tonal button | approved |
| [github.com/STUPA-MAKERS/ui-kit:002290](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/002290_back-closes-dialogs.md) | Back closes an open dialog | approved |
| [github.com/STUPA-MAKERS/ui-kit:002405](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/002405_load-error-face.md) | A failed load without content shows the empty-state face with the error text | approved |
| [github.com/STUPA-MAKERS/ui-kit:002421](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/002421_check-row.md) | A check box in a row group is a row with an inset | approved |
| [github.com/STUPA-MAKERS/ui-kit:002650](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/002650_empty-state-centred-in-tab-and-pane.md) | An empty state that is the content of a page, a tab or a pane is centred in the free area | approved |
| [github.com/STUPA-MAKERS/ui-kit:002760](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/002760_search-window.md) | The kit has one search window with the look of the global search | approved |
| [github.com/STUPA-MAKERS/ui-kit:003079](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003079_small-button-label-centred.md) | The label of a small button sits on its middle | approved |
| [github.com/STUPA-MAKERS/ui-kit:003120](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003120_icon-only-button-link.md) | A link with only an icon is drawn as an icon button | approved |
| [github.com/STUPA-MAKERS/ui-kit:003238](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003238_search-hits-over-dialog.md) | The hits of a search field open over the dialog | approved |
| [github.com/STUPA-MAKERS/ui-kit:003239](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003239_tight-dialog-bottom-space.md) | A tight dialog without a footer keeps the space at its bottom | approved |
| [github.com/STUPA-MAKERS/ui-kit:003288](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003288_search-in-the-field.md) | A searchable picker searches in its own field | approved |
| [github.com/STUPA-MAKERS/ui-kit:003298](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003298_inline-edit.md) | A text renamed in place is app-inline-edit | approved |
| [github.com/STUPA-MAKERS/ui-kit:003321](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003321_repeat-rows.md) | A repeat field shows each row as one card | approved |
| [github.com/STUPA-MAKERS/ui-kit:003379](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003379_field-shown-by-row.md) | A field of a repeat row can depend on another field of the row | approved |
| [github.com/STUPA-MAKERS/ui-kit:003403](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003403_row-blocks-selection-action.md) | A selected row can disable an action of the selection bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:003405](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003405_row-menu-detail-actions.md) | A list row has a ⋮ menu with the actions of its detail | approved |
| [github.com/STUPA-MAKERS/ui-kit:003501](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/controls/003501_path-button-group.md) | The button group has the variant path with arrow gaps | approved |
| [github.com/STUPA-MAKERS/ui-kit:000192](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000192_one-geometry.md) | All list and detail pages share one geometry | approved |
| [github.com/STUPA-MAKERS/ui-kit:000193](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000193_scroll-edges.md) | A scroll area cuts at the edge of a surface | approved |
| [github.com/STUPA-MAKERS/ui-kit:000194](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000194_phone-breakpoint.md) | The phone layout starts below 768 px | approved |
| [github.com/STUPA-MAKERS/ui-kit:000195](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000195_bottom-bar.md) | The phone bottom bar is fixed | approved |
| [github.com/STUPA-MAKERS/ui-kit:000196](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000196_phone-sheets.md) | The phone opens pickers as bottom sheets | approved |
| [github.com/STUPA-MAKERS/ui-kit:000197](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000197_header-actions.md) | A header has a title, at most one action and a menu | approved |
| [github.com/STUPA-MAKERS/ui-kit:000198](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000198_floating-actions.md) | Neu and Speichern float at the bottom | approved |
| [github.com/STUPA-MAKERS/ui-kit:000200](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000200_surfaces.md) | Surfaces step up | approved |
| [github.com/STUPA-MAKERS/ui-kit:000201](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000201_fill-or-centre.md) | Content fills its width or is centred | approved |
| [github.com/STUPA-MAKERS/ui-kit:000202](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000202_top-layer.md) | Dialogs and toasts are on the top layer | approved |
| [github.com/STUPA-MAKERS/ui-kit:000215](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000215_comments-beside.md) | Comments sit beside the fields | approved |
| [github.com/STUPA-MAKERS/ui-kit:000406](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000406_desktop-unchanged.md) | The phone layout does not change the desktop | approved |
| [github.com/STUPA-MAKERS/ui-kit:000407](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000407_mehr-and-search.md) | Mehr and Suche are always in reach | approved |
| [github.com/STUPA-MAKERS/ui-kit:000408](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000408_bottom-inset.md) | Fixed bottom elements sit above the bottom bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:000409](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000409_phone-panes.md) | The phone shows tables as cards | approved |
| [github.com/STUPA-MAKERS/ui-kit:000413](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000413_card-mode.md) | A table in card mode keeps its controls in the card head | approved |
| [github.com/STUPA-MAKERS/ui-kit:000414](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000414_admin-heading.md) | Admin pages share one heading | approved |
| [github.com/STUPA-MAKERS/ui-kit:000415](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000415_balanced-bars.md) | Bars and headers are vertically balanced | approved |
| [github.com/STUPA-MAKERS/ui-kit:000417](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000417_antraege-pattern.md) | Work lists follow the Anträge pattern | approved |
| [github.com/STUPA-MAKERS/ui-kit:000451](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000451_phone-one-pane.md) | The phone shows one pane at a time | approved |
| [github.com/STUPA-MAKERS/ui-kit:000452](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000452_phone-dialog-sheet.md) | A phone dialog is a near-fullscreen sheet | approved |
| [github.com/STUPA-MAKERS/ui-kit:000531](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000531_head-under-sheet.md) | The page head stays in view under an open sheet | approved |
| [github.com/STUPA-MAKERS/ui-kit:000532](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000532_stacked-glass.md) | A sheet over a sheet is as opaque as the first one | approved |
| [github.com/STUPA-MAKERS/ui-kit:000567](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000567_phone-fab-folds.md) | A phone FAB folds to its icon on scroll | approved |
| [github.com/STUPA-MAKERS/ui-kit:000580](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000580_card-end-clears-bottom-bar.md) | The end of a card keeps room above the bottom bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:000601](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000601_scrollbar-below-glass-head.md) | The scroll bar of a list column starts below its head | approved |
| [github.com/STUPA-MAKERS/ui-kit:000602](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000602_composer-bottom-gap.md) | The comment input has the same gap below as at its side | approved |
| [github.com/STUPA-MAKERS/ui-kit:000634](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000634_admin-record-row.md) | A record row in Verwaltung has one anatomy | approved |
| [github.com/STUPA-MAKERS/ui-kit:000635](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000635_discard-with-save.md) | A page with Speichern offers Verwerfen in its header | approved |
| [github.com/STUPA-MAKERS/ui-kit:000660](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000660_nav-rail-shows-active-item.md) | The navigation rail shows the active item | approved |
| [github.com/STUPA-MAKERS/ui-kit:000664](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000664_list-opens-no-item-by-itself.md) | A list page opens no item by itself | approved |
| [github.com/STUPA-MAKERS/ui-kit:000670](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000670_detail-head-icons-and-menu.md) | A detail head has icon buttons and a menu | approved |
| [github.com/STUPA-MAKERS/ui-kit:000672](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000672_content-language-in-page-head.md) | The language of a content editor stands in the page head | approved |
| [github.com/STUPA-MAKERS/ui-kit:000673](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000673_phone-detail-tabs-packed.md) | The tabs of a phone detail are packed at the start | approved |
| [github.com/STUPA-MAKERS/ui-kit:000674](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000674_phone-vote-detail-bar.md) | The phone vote detail uses the bar of the other details | approved |
| [github.com/STUPA-MAKERS/ui-kit:000743](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000743_week-day-lines-on-pull.md) | The day lines of the week grid stay when the hours are pulled | approved |
| [github.com/STUPA-MAKERS/ui-kit:000745](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/000745_week-blocks-overlap.md) | A later entry lies on an earlier one in the week view | approved |
| [github.com/STUPA-MAKERS/ui-kit:001016](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001016_no-sticky-bar-in-tab-pager.md) | A search bar in a paged tab does not stick | approved |
| [github.com/STUPA-MAKERS/ui-kit:001079](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001079_file-viewer-above-everything.md) | The file viewer lies above everything | approved |
| [github.com/STUPA-MAKERS/ui-kit:001081](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001081_phone-pdf-system-viewer.md) | A PDF on a phone opens in the system viewer | approved |
| [github.com/STUPA-MAKERS/ui-kit:001084](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001084_file-viewer-glass-bar.md) | The file viewer is dark frosted glass | approved |
| [github.com/STUPA-MAKERS/ui-kit:001340](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001340_detail-head-equal-inset.md) | A detail head is as far from the top as from the side | approved |
| [github.com/STUPA-MAKERS/ui-kit:001341](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001341_dialog-head-equal-inset.md) | A dialog or sheet head is as far from the top as from the side | approved |
| [github.com/STUPA-MAKERS/ui-kit:001440](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001440_agenda-pane-split-head.md) | The agenda beside the protocol is a split head over its list | approved |
| [github.com/STUPA-MAKERS/ui-kit:001441](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001441_rail-scroll-surface.md) | The scroll part of the navigation rail is a surface | approved |
| [github.com/STUPA-MAKERS/ui-kit:001442](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001442_board-own-surface.md) | Each board lies on a surface of its own | approved |
| [github.com/STUPA-MAKERS/ui-kit:001443](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001443_agenda-items-split-boxes.md) | The TOPs beside the protocol are split boxes like the agenda head | approved |
| [github.com/STUPA-MAKERS/ui-kit:001481](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001481_admin-list-rows.md) | A row of the Verwaltung list is an ordinary list row | approved |
| [github.com/STUPA-MAKERS/ui-kit:001500](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001500_list-title-on-search-edge.md) | A wide list column has no visible title and puts its buttons beside the search | approved |
| [github.com/STUPA-MAKERS/ui-kit:001770](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001770_calendar-day-row-group.md) | The entries of the picked day are a row group without a frame | approved |
| [github.com/STUPA-MAKERS/ui-kit:001780](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001780_calendar-month-segments.md) | Each day of the month grid is a segment of its own | approved |
| [github.com/STUPA-MAKERS/ui-kit:001890](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001890_form-head-bar.md) | A form in place of a detail has the head bar of "Antrag bearbeiten" | approved |
| [github.com/STUPA-MAKERS/ui-kit:001895](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001895_scroll-lock-any-close-order.md) | The page scrolls again when the last overlay closes, in any order | approved |
| [github.com/STUPA-MAKERS/ui-kit:001930](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001930_pane-page-rail-stays.md) | A pane page scrolls inside itself, so the rail stays in place | approved |
| [github.com/STUPA-MAKERS/ui-kit:001946](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/001946_calendar-chips-below-search.md) | The Kalender filter chips stand in a row of their own below the search | approved |
| [github.com/STUPA-MAKERS/ui-kit:002010](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/002010_solid-bars.md) | Bars and heads are solid, and only floating boxes are glass | approved |
| [github.com/STUPA-MAKERS/ui-kit:002011](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/002011_bar-edge-visible.md) | No resting surface at the edge of a bar has the colour of the bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:002420](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/002420_head-opaque-before-script.md) | A head is opaque before the page notes that content scrolls under it | approved |
| [github.com/STUPA-MAKERS/ui-kit:003133](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003133_rail-short-labels.md) | A rail label never breaks inside a word, and a long one has a short rail name | approved |
| [github.com/STUPA-MAKERS/ui-kit:003244](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003244_dialog-body-round-frame.md) | The body of a dialog scrolls in a round frame | approved |
| [github.com/STUPA-MAKERS/ui-kit:003290](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003290_form-head-icon-corner.md) | The icon of a form head stands as far from the side as from the top | approved |
| [github.com/STUPA-MAKERS/ui-kit:003490](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003490_no-footer.md) | The shell shows no footer | approved |
| [github.com/STUPA-MAKERS/ui-kit:003491](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003491_info-menu.md) | The menu Info holds the copyright line and the legal links | approved |
| [github.com/STUPA-MAKERS/ui-kit:003492](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003492_public-screen-fills.md) | A public screen fills the window like a signed-in page | approved |
| [github.com/STUPA-MAKERS/ui-kit:003493](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003493_public-title-top-left.md) | A public page shows its title only to a screen reader | approved |
| [github.com/STUPA-MAKERS/ui-kit:003494](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003494_wizard-fills-window.md) | The wizard screen is one window high with a wide sheet | approved |
| [github.com/STUPA-MAKERS/ui-kit:003800](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003800_wizard-body-round-frame.md) | The body of the wizard scrolls in a round frame | approved |
| [github.com/STUPA-MAKERS/ui-kit:003801](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003801_wizard-discard-in-bar.md) | On a phone the wizard discards its draft from the bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:003802](.upstream/github.com/STUPA-MAKERS/ui-kit/requirements/non-functional/usability/layout/003802_wizard-no-step-line.md) | Beside the stepper the wizard shows no step line | approved |
| [github.com/STUPA-MAKERS/ui-kit:002219](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/actions/002219_action-model.md) | An action is data, and the screen places it | approved |
| [github.com/STUPA-MAKERS/ui-kit:002200](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002200_apps-fill-screens.md) | An app only fills the screens of the kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:002201](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002201_screen-catalogue.md) | The kit has one screen for each page pattern | approved |
| [github.com/STUPA-MAKERS/ui-kit:002202](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002202_data-driven-components.md) | A kit component is driven by its inputs | approved |
| [github.com/STUPA-MAKERS/ui-kit:002203](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002203_domain-views-in-kit.md) | Domain views are kit components | approved |
| [github.com/STUPA-MAKERS/ui-kit:002204](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002204_view-models.md) | A kit view model is a typed interface of the kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:002205](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002205_no-app-styles.md) | An app has no stylesheet of its own | approved |
| [github.com/STUPA-MAKERS/ui-kit:002206](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002206_ui-features-everywhere.md) | Every UI feature of the kit is on in every app | approved |
| [github.com/STUPA-MAKERS/ui-kit:002207](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002207_one-app-config.md) | An app configures the kit in one provider | approved |
| [github.com/STUPA-MAKERS/ui-kit:002208](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002208_texts-through-inputs.md) | Content texts come from the app, control texts from the kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:002209](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002209_showcase.md) | Every screen and domain view has a page in the kit showcase | approved |
| [github.com/STUPA-MAKERS/ui-kit:002213](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/architecture/002213_style-ratchet.md) | The style lines of an app only fall until they reach zero | approved |
| [github.com/STUPA-MAKERS/ui-kit:002224](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/config/002224_routes-from-helpers.md) | An app builds the routes of a screen with a kit helper | approved |
| [github.com/STUPA-MAKERS/ui-kit:002225](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/config/002225_ports.md) | App data reaches the shell only through ports | approved |
| [github.com/STUPA-MAKERS/ui-kit:002226](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/config/002226_display-settings-in-shell.md) | The display settings and the accessibility menu are part of the shell | approved |
| [github.com/STUPA-MAKERS/ui-kit:002222](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/forms/002222_form-definition.md) | A form is built from a definition | approved |
| [github.com/STUPA-MAKERS/ui-kit:002255](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/forms/002255_field-def.md) | A field of a form is a FieldDef of a fixed kind | approved |
| [github.com/STUPA-MAKERS/ui-kit:002256](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/forms/002256_form-behaviour.md) | A form reports its value, its validity and its dirty state | approved |
| [github.com/STUPA-MAKERS/ui-kit:003421](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/forms/003421_lookup-field.md) | A lookup field searches its options through the app | approved |
| [github.com/STUPA-MAKERS/ui-kit:002293](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/material/002293_material-inside-wrappers.md) | A kit component may use an M3 component of Angular Material inside | approved |
| [github.com/STUPA-MAKERS/ui-kit:002294](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/material/002294_material-tokens-from-kit.md) | The M3 system tokens of Material come from the kit tokens | approved |
| [github.com/STUPA-MAKERS/ui-kit:002295](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/material/002295_material-display-modes.md) | The display modes reach the Material components | approved |
| [github.com/STUPA-MAKERS/ui-kit:002251](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/overlays/002251_dialog.md) | A dialog has a head, a body and a footer group | approved |
| [github.com/STUPA-MAKERS/ui-kit:002252](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/overlays/002252_sheets.md) | Side sheets, bottom sheets and select sheets have one frame | approved |
| [github.com/STUPA-MAKERS/ui-kit:002253](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/overlays/002253_toasts.md) | A toast is sent through the toast service | approved |
| [github.com/STUPA-MAKERS/ui-kit:002214](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/packages/002214_entry-points.md) | The kit has six kinds of entry points | approved |
| [github.com/STUPA-MAKERS/ui-kit:002215](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/packages/002215_layer-direction.md) | An entry point imports only the layers below it | approved |
| [github.com/STUPA-MAKERS/ui-kit:002216](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002216_screen-anatomy.md) | A screen has a head, a body and fixed places for the rest | approved |
| [github.com/STUPA-MAKERS/ui-kit:002217](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002217_screen-inputs.md) | A screen takes its frame as data and its content as slots | approved |
| [github.com/STUPA-MAKERS/ui-kit:002218](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002218_list-detail-contract.md) | The list/detail screen owns the list, the panes and the URL state | approved |
| [github.com/STUPA-MAKERS/ui-kit:002240](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002240_list-detail-screen.md) | The list/detail screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002241](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002241_detail-screen.md) | The detail screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002242](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002242_form-screen.md) | The form screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002243](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002243_wizard-screen.md) | The wizard screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002244](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002244_settings-screen.md) | The settings screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002245](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002245_public-screen.md) | The public screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002246](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002246_status-screen.md) | The status screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002247](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002247_board-screen.md) | The board screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002248](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002248_calendar-screen.md) | The calendar screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002249](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002249_graph-screen.md) | The graph screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002250](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002250_editor-screen.md) | The editor screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002257](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002257_records-screen.md) | The records screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002258](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002258_record-section.md) | The record section has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002259](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002259_sections-screen.md) | The sections screen has a fixed interface | approved |
| [github.com/STUPA-MAKERS/ui-kit:002792](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002792_code-rows.md) | A row shows code in the monospace font | approved |
| [github.com/STUPA-MAKERS/ui-kit:002793](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002793_external-rows.md) | A row can link to another site | approved |
| [github.com/STUPA-MAKERS/ui-kit:002794](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002794_group-tone.md) | A row group of a list screen can have the warning colour | approved |
| [github.com/STUPA-MAKERS/ui-kit:002795](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002795_list-screen-scope-tools-body.md) | The list/detail screen has a scope, tools and a body in place of the rows | approved |
| [github.com/STUPA-MAKERS/ui-kit:002796](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002796_list-screen-reset.md) | The list/detail screen can reset the search and the filters | approved |
| [github.com/STUPA-MAKERS/ui-kit:002797](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/002797_columns.md) | A detail body can have two columns | approved |
| [github.com/STUPA-MAKERS/ui-kit:003075](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/003075_nested-rows.md) | A row of a tree list tells its level | approved |
| [github.com/STUPA-MAKERS/ui-kit:003291](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/screens/003291_form-head.md) | Every form head is the one component app-form-head | approved |
| [github.com/STUPA-MAKERS/ui-kit:002260](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002260_framework-config.md) | provideFramework takes one FrameworkConfig | approved |
| [github.com/STUPA-MAKERS/ui-kit:002261](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002261_port-types.md) | The ports have fixed types | approved |
| [github.com/STUPA-MAKERS/ui-kit:002262](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002262_route-helpers.md) | The route helpers have fixed signatures | approved |
| [github.com/STUPA-MAKERS/ui-kit:002263](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002263_frames.md) | The shell has four frames | approved |
| [github.com/STUPA-MAKERS/ui-kit:002264](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002264_menus.md) | The help, accessibility and account menus come from the shell | approved |
| [github.com/STUPA-MAKERS/ui-kit:002292](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002292_barrier-report-entry.md) | The accessibility menu has an entry to report a barrier | approved |
| [github.com/STUPA-MAKERS/ui-kit:002798](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/shell/002798_external-statement.md) | The accessibility statement can be on another site | approved |
| [github.com/STUPA-MAKERS/ui-kit:002220](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/state/002220_load-state.md) | A load state is one type for every view | approved |
| [github.com/STUPA-MAKERS/ui-kit:002221](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/state/002221_ui-state-in-kit.md) | A kit component holds its UI state and the app holds the data | approved |
| [github.com/STUPA-MAKERS/ui-kit:002228](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/testing/002228_tests-in-kit.md) | The kit tests a view, the app tests its adapter | approved |
| [github.com/STUPA-MAKERS/ui-kit:002229](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/testing/002229_api-change.md) | A change of a public kit API comes with the change of every app | approved |
| [github.com/STUPA-MAKERS/ui-kit:002223](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/texts/002223_kit-catalogue.md) | The texts of the kit have keys that an admin can override | approved |
| [github.com/STUPA-MAKERS/ui-kit:002237](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/texts/002237_view-texts.md) | Each view brings its own texts | approved |
| [github.com/STUPA-MAKERS/ui-kit:002230](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002230_screen-head.md) | The head of a screen is a ScreenHead | approved |
| [github.com/STUPA-MAKERS/ui-kit:002231](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002231_action-type.md) | The Action type has a fixed set of fields | approved |
| [github.com/STUPA-MAKERS/ui-kit:002232](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002232_list-row.md) | A row of a list is a ListRow | approved |
| [github.com/STUPA-MAKERS/ui-kit:002233](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002233_filter-sort-search.md) | Filters, sort and search are FilterDef, SortDef and SearchDef | approved |
| [github.com/STUPA-MAKERS/ui-kit:002234](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002234_load-state-type.md) | LoadState has four cases | approved |
| [github.com/STUPA-MAKERS/ui-kit:002235](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002235_screen-tab.md) | A tab of a screen is a ScreenTab with a slot | approved |
| [github.com/STUPA-MAKERS/ui-kit:002236](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/types/002236_route-link.md) | A link is a RouteLink | approved |
| [github.com/STUPA-MAKERS/ui-kit:002227](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002227_view-contract.md) | Each domain view has a contract spec before it is built | approved |
| [github.com/STUPA-MAKERS/ui-kit:002270](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002270_graph-view.md) | The graph view takes the canvas, the layout and the kind colours | approved |
| [github.com/STUPA-MAKERS/ui-kit:002271](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002271_board-view.md) | The board views take the board, the rows, the list and the tiles | approved |
| [github.com/STUPA-MAKERS/ui-kit:002272](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002272_calendar-view.md) | The calendar views take the grid, the week, the day list and the entry sheets | approved |
| [github.com/STUPA-MAKERS/ui-kit:002273](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002273_protocol-view.md) | The protocol views take the TOP sheet and the protocol bar | approved |
| [github.com/STUPA-MAKERS/ui-kit:002274](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002274_voting-view.md) | The voting views take votes, ballots and a voting port | approved |
| [github.com/STUPA-MAKERS/ui-kit:002275](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002275_meeting-view.md) | The meeting views take the agenda, the attendance and the dock | approved |
| [github.com/STUPA-MAKERS/ui-kit:002276](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002276_chat-view.md) | The chat view takes messages, events and a file port | approved |
| [github.com/STUPA-MAKERS/ui-kit:002277](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002277_flow-editor-view.md) | The flow editor views take the inspectors, the transition lists and the guard editor | approved |
| [github.com/STUPA-MAKERS/ui-kit:002278](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002278_form-editor-view.md) | The form editor view takes the body of the Formular-Editor | approved |
| [github.com/STUPA-MAKERS/ui-kit:002279](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002279_plan-table-view.md) | The plan views take the line table, the tree rows and the sums | approved |
| [github.com/STUPA-MAKERS/ui-kit:002280](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002280_activity-view.md) | The activity view takes entries | approved |
| [github.com/STUPA-MAKERS/ui-kit:002791](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/002791_uml-view.md) | The UML view takes the drawing of the spec explorer | approved |
| [github.com/STUPA-MAKERS/ui-kit:003131](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/003131_team-board-icon.md) | A team board shows the icon of the teams | approved |
| [github.com/STUPA-MAKERS/ui-kit:003295](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/003295_editable-card-moves.md) | A card that the board marks as editable moves on a read-only board | approved |
| [github.com/STUPA-MAKERS/ui-kit:003323](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/003323_form-editor-settings-lists.md) | The settings and lists of the form editor are row groups | approved |
| [github.com/STUPA-MAKERS/ui-kit:003455](.upstream/github.com/STUPA-MAKERS/ui-kit/style/framework/views/003455_form-editor-audience.md) | The tab Formular of the form editor sets the audience | approved |
| [github.com/STUPA-MAKERS/ui-kit:000074](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000074_production-build.md) | Run the production build after style changes | approved |
| [github.com/STUPA-MAKERS/ui-kit:000075](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000075_narrow-with-as.md) | A template narrows a signal with as | approved |
| [github.com/STUPA-MAKERS/ui-kit:000076](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000076_tailwind-borders.md) | A Tailwind border has a style | approved |
| [github.com/STUPA-MAKERS/ui-kit:000078](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000078_after-next-render.md) | Wait for a render with afterNextRender | approved |
| [github.com/STUPA-MAKERS/ui-kit:000079](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000079_ui-kit-parts.md) | Shared UI parts live in the ui-kit | approved |
| [github.com/STUPA-MAKERS/ui-kit:000080](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000080_standalone-components.md) | Components are standalone with own files | approved |
| [github.com/STUPA-MAKERS/ui-kit:000395](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000395_semantic-tokens.md) | Components use semantic colour tokens | approved |
| [github.com/STUPA-MAKERS/ui-kit:000636](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000636_no-unused-class.md) | A component stylesheet has no class without a use | approved |
| [github.com/STUPA-MAKERS/ui-kit:000637](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/000637_admin-container-widths.md) | Container queries in Verwaltung use three named widths | approved |
| [github.com/STUPA-MAKERS/ui-kit:003112](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/003112_no-template-comments.md) | A template has no comments | approved |
| [github.com/STUPA-MAKERS/ui-kit:003113](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/003113_switch-for-many-cases.md) | A choice of three or more cases is a switch | approved |
| [github.com/STUPA-MAKERS/ui-kit:003114](.upstream/github.com/STUPA-MAKERS/ui-kit/style/frontend/angular/003114_shared-markup-is-a-component.md) | Markup that two templates repeat is one component | approved |
| [github.com/STUPA-MAKERS/ui-kit:000034](.upstream/github.com/STUPA-MAKERS/ui-kit/style/shared/writing/000034_ste-english.md) | Repository texts are written in STE English | approved |
| [github.com/STUPA-MAKERS/ui-kit:000035](.upstream/github.com/STUPA-MAKERS/ui-kit/style/shared/writing/000035_stupa-in-capitals.md) | STUPA is written in capitals | approved |
| [github.com/STUPA-MAKERS/ui-kit:000036](.upstream/github.com/STUPA-MAKERS/ui-kit/style/shared/writing/000036_no-task-references.md) | Texts do not refer to old tasks | approved |
| [github.com/STUPA-MAKERS/ui-kit:000037](.upstream/github.com/STUPA-MAKERS/ui-kit/style/shared/writing/000037_current-fact.md) | Texts state the current fact | approved |
| [github.com/STUPA-MAKERS/ui-kit:000038](.upstream/github.com/STUPA-MAKERS/ui-kit/style/shared/writing/000038_true-docstrings.md) | A docstring is true | approved |
| [github.com/STUPA-MAKERS/ui-kit:000051](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000051_commits.md) | Commits are unsigned and have no trailers | approved |
| [github.com/STUPA-MAKERS/ui-kit:000052](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000052_no-auto-merge.md) | A pull request is never set to auto-merge | approved |
| [github.com/STUPA-MAKERS/ui-kit:000053](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000053_release-tags.md) | Only the owner tags a release | approved |
| [github.com/STUPA-MAKERS/ui-kit:000054](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000054_merge-go.md) | A merge needs the go of the owner | approved |
| [github.com/STUPA-MAKERS/ui-kit:000055](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000055_ui-screenshots.md) | A UI change is approved on screenshots | approved |
| [github.com/STUPA-MAKERS/ui-kit:000056](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000056_ui-kit-flow.md) | ui-kit changes go to ui-kit development first | approved |
| [github.com/STUPA-MAKERS/ui-kit:000224](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000224_target-development.md) | An app pull request targets development | approved |
| [github.com/STUPA-MAKERS/ui-kit:000225](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000225_found-bugs.md) | A found bug is fixed, a behaviour change is asked | approved |
| [github.com/STUPA-MAKERS/ui-kit:000423](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000423_one-pr-per-package.md) | One branch and one pull request per package | approved |
| [github.com/STUPA-MAKERS/ui-kit:000424](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000424_sync-main.md) | Sync main into development first | approved |
| [github.com/STUPA-MAKERS/ui-kit:000436](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000436_release-flow.md) | A release goes from development to main by pull request | approved |
| [github.com/STUPA-MAKERS/ui-kit:000628](.upstream/github.com/STUPA-MAKERS/ui-kit/workflow/changes/git/000628_required-checks.md) | The branches development and main require the CI checks | approved |
| [github.com/frederikbeimgraben/spezi-functional:000001](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000001_body-shape.md) | A function body has one shape | approved |
| [github.com/frederikbeimgraben/spezi-functional:000002](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000002_readability-limit.md) | An expression is at most three levels deep | approved |
| [github.com/frederikbeimgraben/spezi-functional:000003](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000003_bind-once.md) | A local is bound once | approved |
| [github.com/frederikbeimgraben/spezi-functional:000004](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000004_no-mutation.md) | A value is not mutated | approved |
| [github.com/frederikbeimgraben/spezi-functional:000005](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000005_comprehensions.md) | Comprehensions instead of loops | approved |
| [github.com/frederikbeimgraben/spezi-functional:000006](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000006_exhaustive-match.md) | A match is exhaustive | approved |
| [github.com/frederikbeimgraben/spezi-functional:000007](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000007_frozen-data.md) | A data type is immutable | approved |
| [github.com/frederikbeimgraben/spezi-functional:000008](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000008_exceptions.md) | The exceptions of the functional style are named | approved |
| [github.com/frederikbeimgraben/spezi-functional:000009](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000009_readability-length.md) | An expression has at most 8 lines | approved |
| [github.com/frederikbeimgraben/spezi-functional:000010](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000010_effect-loop.md) | A loop that only causes effects is a for statement | approved |
| [github.com/frederikbeimgraben/spezi-functional:000011](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000011_match-from-three.md) | A branch with three or more outcomes is a match | approved |
| [github.com/frederikbeimgraben/spezi-functional:000012](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000012_two-outcomes.md) | A branch with two values is a conditional expression | approved |
| [github.com/frederikbeimgraben/spezi-functional:000013](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000013_flat-conditional.md) | A conditional expression is nested at most one level | approved |
| [github.com/frederikbeimgraben/spezi-functional:000014](.upstream/github.com/frederikbeimgraben/spezi-functional/style/shared/functional/000014_frozen-fields.md) | The collection fields of a data type are immutable | approved |
| [github.com/frederikbeimgraben/spezi-python:000003](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/docs/000003_docstrings.md) | Each module, class and function has a docstring | approved |
| [github.com/frederikbeimgraben/spezi-python:000022](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/docs/000022_no-body-comments.md) | A function body holds no comment | approved |
| [github.com/frederikbeimgraben/spezi-python:000011](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/errors/000011_base-exception.md) | A Python package has one base exception class | approved |
| [github.com/frederikbeimgraben/spezi-python:000012](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/errors/000012_entry-point-catch.md) | The entry point catches only three exceptions | approved |
| [github.com/frederikbeimgraben/spezi-python:000034](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/errors/000034_exception-subclass.md) | Each exception class of a package is a subclass of its base exception | approved |
| [github.com/frederikbeimgraben/spezi-python:000004](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000004_python-means.md) | Python code binds a local once | approved |
| [github.com/frederikbeimgraben/spezi-python:000023](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000023_no-mutation-means.md) | Python code changes no value in place | approved |
| [github.com/frederikbeimgraben/spezi-python:000024](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000024_comprehension-means.md) | Python code builds a value with a comprehension | approved |
| [github.com/frederikbeimgraben/spezi-python:000025](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000025_assert-never.md) | A match that the type checker cannot see as exhaustive ends with assert_never | approved |
| [github.com/frederikbeimgraben/spezi-python:000027](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/functional/000027_immutable-field-types.md) | A collection field has the type tuple, frozenset or Mapping | approved |
| [github.com/frederikbeimgraben/spezi-python:000005](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000005_ruff-clean.md) | ruff reports no warning | approved |
| [github.com/frederikbeimgraben/spezi-python:000006](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000006_ruff-format.md) | ruff format changes nothing | approved |
| [github.com/frederikbeimgraben/spezi-python:000028](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000028_ruff-rules.md) | The rule selection of ruff holds these rules | approved |
| [github.com/frederikbeimgraben/spezi-python:000029](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000029_explicit-selection.md) | The rule selection of ruff is an explicit list | approved |
| [github.com/frederikbeimgraben/spezi-python:000030](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/lint/000030_noqa.md) | Code turns off a ruff rule only when it cannot obey it | approved |
| [github.com/frederikbeimgraben/spezi-python:000017](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/naming/000017_private-names.md) | A name that a module does not export starts with _ | approved |
| [github.com/frederikbeimgraben/spezi-python:000008](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000008_mirror-package.md) | tests/ mirrors the folders of a package with subpackages | approved |
| [github.com/frederikbeimgraben/spezi-python:000009](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000009_test-functions.md) | A Python test is a function test_<behavior> | approved |
| [github.com/frederikbeimgraben/spezi-python:000010](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000010_checked-tests.md) | The code checks also apply to the tests | approved |
| [github.com/frederikbeimgraben/spezi-python:000031](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000031_test-file-names.md) | A Python test file has the name test_<topic>.py | approved |
| [github.com/frederikbeimgraben/spezi-python:000032](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000032_assert-checks.md) | A Python test checks its result with assert | approved |
| [github.com/frederikbeimgraben/spezi-python:000033](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/testing/000033_no-test-classes.md) | A Python test is not in a class | approved |
| [github.com/frederikbeimgraben/spezi-python:000002](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000002_strict-types.md) | basedpyright reports no error | approved |
| [github.com/frederikbeimgraben/spezi-python:000020](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000020_no-explicit-any.md) | Python code uses no explicit Any | approved |
| [github.com/frederikbeimgraben/spezi-python:000021](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/typing/000021_closed-sets.md) | A closed set of values is an Enum or a Literal | approved |
| [github.com/frederikbeimgraben/spezi-python:000001](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/version/000001_python-313.md) | Python code needs Python 3.13 or later | approved |
| [github.com/frederikbeimgraben/spezi-python:000018](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/version/000018_ruff-target.md) | The target version of ruff is Python 3.13 | approved |
| [github.com/frederikbeimgraben/spezi-python:000019](.upstream/github.com/frederikbeimgraben/spezi-python/style/python/version/000019_basedpyright-target.md) | The Python version of basedpyright is 3.13 | approved |
| [github.com/frederikbeimgraben/spezi:000045](.upstream/github.com/frederikbeimgraben/spezi/agents/work/approval/000045_one-spec-per-question.md) | An agent asks for the approval of one spec in one question | approved |
| [github.com/frederikbeimgraben/spezi:000046](.upstream/github.com/frederikbeimgraben/spezi/agents/work/approval/000046_show-the-whole-spec.md) | An agent shows the whole spec for its approval | approved |
| [github.com/frederikbeimgraben/spezi:000043](.upstream/github.com/frederikbeimgraben/spezi/agents/work/questions/000043_ask-each-detail.md) | An agent asks the user about each open detail | approved |
| [github.com/frederikbeimgraben/spezi:000044](.upstream/github.com/frederikbeimgraben/spezi/agents/work/questions/000044_follow-the-spec.md) | To follow a spec is not an assumption | approved |
| [github.com/frederikbeimgraben/spezi:000345](.upstream/github.com/frederikbeimgraben/spezi/agents/work/questions/000345_one-detail-per-question.md) | An agent asks about one detail in one question | approved |
| [github.com/frederikbeimgraben/spezi:000018](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000018_only-the-rule.md) | A spec contains only the rule | approved |
| [github.com/frederikbeimgraben/spezi:000019](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000019_one-thing.md) | One rule controls one thing | approved |
| [github.com/frederikbeimgraben/spezi:000020](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000020_examinable.md) | A rule can be examined | approved |
| [github.com/frederikbeimgraben/spezi:000021](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000021_must-and-must-not.md) | The rule text uses must and must not | approved |
| [github.com/frederikbeimgraben/spezi:000022](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000022_reason.md) | A rule gives its reason | approved |
| [github.com/frederikbeimgraben/spezi:000023](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000023_test.md) | A rule names its test | approved |
| [github.com/frederikbeimgraben/spezi:000024](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000024_current-rule.md) | A spec states the current rule | approved |
| [github.com/frederikbeimgraben/spezi:000025](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000025_ste.md) | A spec is written in ASD-STE100 | approved |
| [github.com/frederikbeimgraben/spezi:000026](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000026_product-terms.md) | Product terms stay as the product shows them | approved |
| [github.com/frederikbeimgraben/spezi:000097](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000097_present-tense-facts.md) | A fact in a rule is in the present tense | approved |
| [github.com/frederikbeimgraben/spezi:000098](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000098_short-keeps-reason.md) | A shorter version of a rule keeps the cause | approved |
| [github.com/frederikbeimgraben/spezi:000099](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000099_unit-tests-key.md) | The unit tests of a rule are in tests | approved |
| [github.com/frederikbeimgraben/spezi:000100](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000100_dates.md) | A spec shows a date only when the rule depends on it | approved |
| [github.com/frederikbeimgraben/spezi:000101](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000101_no-tickets.md) | A spec does not refer to tickets, pull requests or threads | approved |
| [github.com/frederikbeimgraben/spezi:000102](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000102_english.md) | A spec is in English | approved |
| [github.com/frederikbeimgraben/spezi:000103](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000103_instruction-length.md) | An instruction has at most 20 words | approved |
| [github.com/frederikbeimgraben/spezi:000104](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000104_description-length.md) | A description has at most 25 words | approved |
| [github.com/frederikbeimgraben/spezi:000105](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000105_active-voice.md) | A spec uses the active voice | approved |
| [github.com/frederikbeimgraben/spezi:000106](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000106_one-instruction.md) | One sentence holds one instruction | approved |
| [github.com/frederikbeimgraben/spezi:000107](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000107_one-word.md) | A spec uses one word for one thing | approved |
| [github.com/frederikbeimgraben/spezi:000108](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000108_no-ing.md) | A spec uses no -ing form as a noun or an adjective | approved |
| [github.com/frederikbeimgraben/spezi:000346](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/content/000346_measurable-words.md) | A rule gives a value for a quality word | approved |
| [github.com/frederikbeimgraben/spezi:000042](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/decisions/000042_whole-decision.md) | A decision spec has fixed sections | approved |
| [github.com/frederikbeimgraben/spezi:000109](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/decisions/000109_one-decision.md) | A decision spec records one decision | approved |
| [github.com/frederikbeimgraben/spezi:000008](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000008_copy-the-template.md) | A new spec starts as a copy of the template | approved |
| [github.com/frederikbeimgraben/spezi:000009](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000009_front-matter.md) | A spec starts with a YAML front matter | approved |
| [github.com/frederikbeimgraben/spezi:000010](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000010_status.md) | The status shows the approval | approved |
| [github.com/frederikbeimgraben/spezi:000011](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000011_one-rule-per-file.md) | One file holds one rule | approved |
| [github.com/frederikbeimgraben/spezi:000012](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000012_rule-id.md) | The rule ID has kind, path and number | approved |
| [github.com/frederikbeimgraben/spezi:000013](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000013_unique-number.md) | The number is the identity of a rule | approved |
| [github.com/frederikbeimgraben/spezi:000014](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000014_moved-rule.md) | A moved rule keeps its number | approved |
| [github.com/frederikbeimgraben/spezi:000015](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000015_labels.md) | Labels in a rule are fixed | approved |
| [github.com/frederikbeimgraben/spezi:000016](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000016_file-name.md) | The file name is number and name | approved |
| [github.com/frederikbeimgraben/spezi:000017](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000017_spec-reference.md) | Code refers to a rule with (spec <number>) | approved |
| [github.com/frederikbeimgraben/spezi:000110](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000110_copy-with-new.md) | spezi new makes the copy of the template | approved |
| [github.com/frederikbeimgraben/spezi:000111](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000111_front-matter-block.md) | A spec starts with a front matter block | approved |
| [github.com/frederikbeimgraben/spezi:000112](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000112_valid-yaml.md) | The front matter is valid YAML | approved |
| [github.com/frederikbeimgraben/spezi:000113](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000113_no-other-keys.md) | The front matter has no other keys | approved |
| [github.com/frederikbeimgraben/spezi:000114](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000114_paths-exist.md) | Each path of the front matter exists | approved |
| [github.com/frederikbeimgraben/spezi:000115](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000115_no-body-metadata.md) | The body holds no metadata | approved |
| [github.com/frederikbeimgraben/spezi:000116](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000116_approval-in-words.md) | An agent sets approved only after the approval in words | approved |
| [github.com/frederikbeimgraben/spezi:000117](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000117_replaced-is-named.md) | A replaced rule is in replaces of a rule in force | approved |
| [github.com/frederikbeimgraben/spezi:000118](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000118_replaced-by-list.md) | replaced_by lists each rule that replaces the rule | approved |
| [github.com/frederikbeimgraben/spezi:000119](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000119_body-order.md) | The body has the title, the rule text and the labels | approved |
| [github.com/frederikbeimgraben/spezi:000120](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000120_no-other-headings.md) | A spec uses no other headings | approved |
| [github.com/frederikbeimgraben/spezi:000121](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000121_id-from-path.md) | The file does not hold the rule ID | approved |
| [github.com/frederikbeimgraben/spezi:000122](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000122_next-number.md) | A new rule gets the highest number plus one | approved |
| [github.com/frederikbeimgraben/spezi:000123](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000123_renumber-on-conflict.md) | The later pull request gives its specs new numbers | approved |
| [github.com/frederikbeimgraben/spezi:000124](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000124_never-reuse.md) | A number is never used again | approved |
| [github.com/frederikbeimgraben/spezi:000126](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000126_label-paragraph.md) | A label starts its own paragraph | approved |
| [github.com/frederikbeimgraben/spezi:000127](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000127_labels-last.md) | The labels come after the rule text and the sections | approved |
| [github.com/frederikbeimgraben/spezi:000128](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000128_reference-list.md) | One reference can hold a list of rules | approved |
| [github.com/frederikbeimgraben/spezi:000129](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000129_no-range.md) | A reference holds no range of numbers | approved |
| [github.com/frederikbeimgraben/spezi:000130](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000130_no-bare-number.md) | A Markdown file has no rule number outside a reference | approved |
| [github.com/frederikbeimgraben/spezi:000199](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000199_new-key-same-pr.md) | A new key of the front matter changes the model in the same pull request | approved |
| [github.com/frederikbeimgraben/spezi:000200](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000200_no-way-back.md) | A replaced or removed spec stays out of force | approved |
| [github.com/frederikbeimgraben/spezi:000201](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000201_comeback-new-spec.md) | A rule that comes back gets a new spec | approved |
| [github.com/frederikbeimgraben/spezi:000405](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/format/000405_no-break-in-sentence.md) | A sentence in Markdown has no line break | approved |
| [github.com/frederikbeimgraben/spezi:000004](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000004_tree.md) | The tree sorts by kind, then by area and topic | approved |
| [github.com/frederikbeimgraben/spezi:000005](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000005_folder-names.md) | Folder names are lower case kebab case | approved |
| [github.com/frederikbeimgraben/spezi:000006](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000006_one-place.md) | A rule is written in one place | approved |
| [github.com/frederikbeimgraben/spezi:000007](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000007_index.md) | The index lists every rule | approved |
| [github.com/frederikbeimgraben/spezi:000051](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000051_project-rules-only.md) | specs/ holds the rules of the project and the files of the kit | approved |
| [github.com/frederikbeimgraben/spezi:000131](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000131_kind-order.md) | A rule goes to the first kind that applies | approved |
| [github.com/frederikbeimgraben/spezi:000132](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000132_area-topic.md) | Below the kind folder are the area and the topic | approved |
| [github.com/frederikbeimgraben/spezi:000133](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000133_topic-folder.md) | A rule is in the topic folder that it controls | approved |
| [github.com/frederikbeimgraben/spezi:000134](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000134_owning-area.md) | A rule for two areas is in the area that owns the code | approved |
| [github.com/frederikbeimgraben/spezi:000135](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000135_index-copies.md) | The index lists the rules of the copies | approved |
| [github.com/frederikbeimgraben/spezi:000136](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000136_index-not-by-hand.md) | Nobody changes the index by hand | approved |
| [github.com/frederikbeimgraben/spezi:000137](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/layout/000137_index-in-pr.md) | A pull request with a new rule updates the index | approved |
| [github.com/frederikbeimgraben/spezi:000027](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000027_whole-format.md) | A protocol spec has fixed sections | approved |
| [github.com/frederikbeimgraben/spezi:000028](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000028_schema-file.md) | A JSON format has a JSON Schema file beside its spec | approved |
| [github.com/frederikbeimgraben/spezi:000029](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000029_checked-example.md) | A protocol has a complete example | approved |
| [github.com/frederikbeimgraben/spezi:000030](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000030_breaking-change.md) | A change that breaks a format is a new protocol spec | approved |
| [github.com/frederikbeimgraben/spezi:000031](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000031_code-against-schema.md) | A test checks the output of the code against the schema | approved |
| [github.com/frederikbeimgraben/spezi:000032](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000032_protocols-key.md) | A rule names the formats that it uses | approved |
| [github.com/frederikbeimgraben/spezi:000138](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000138_one-format.md) | A protocol spec describes one format | approved |
| [github.com/frederikbeimgraben/spezi:000139](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000139_format-in-one-spec.md) | One format is in one protocol spec | approved |
| [github.com/frederikbeimgraben/spezi:000140](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000140_schema-dialect.md) | A schema uses JSON Schema 2020-12 | approved |
| [github.com/frederikbeimgraben/spezi:000141](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000141_schema-by-hand.md) | A person writes the schema file | approved |
| [github.com/frederikbeimgraben/spezi:000142](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000142_no-schema-for-other.md) | A format that is not JSON has no schema file | approved |
| [github.com/frederikbeimgraben/spezi:000143](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000143_schema-table.md) | A format that is not JSON has a table in Schema | approved |
| [github.com/frederikbeimgraben/spezi:000144](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000144_json-is-schema.md) | Each JSON file below protocols is a schema file | approved |
| [github.com/frederikbeimgraben/spezi:000145](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000145_example-matches-schema.md) | A JSON example matches its schema | approved |
| [github.com/frederikbeimgraben/spezi:000146](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000146_version-number.md) | The version of a format is a whole number from 1 | approved |
| [github.com/frederikbeimgraben/spezi:000147](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000147_compatible-in-place.md) | A compatible change keeps the spec and its version | approved |
| [github.com/frederikbeimgraben/spezi:000148](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000148_old-format-replaced.md) | The old format is replaced when the product drops it | approved |
| [github.com/frederikbeimgraben/spezi:000149](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000149_compatible-changes.md) | Only two changes of a format are compatible | approved |
| [github.com/frederikbeimgraben/spezi:000150](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000150_test-makes-format.md) | The test makes the format with the code | approved |
| [github.com/frederikbeimgraben/spezi:000151](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000151_test-reads-fixture.md) | The test of a read format validates its fixture | approved |
| [github.com/frederikbeimgraben/spezi:000152](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000152_no-empty-protocols.md) | A spec without a format has no key protocols | approved |
| [github.com/frederikbeimgraben/spezi:000153](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/protocols/000153_protocols-in-force.md) | Each entry of protocols is in force | approved |
| [github.com/frederikbeimgraben/spezi:000047](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000047_foreign-reference.md) | A reference to a rule of a different repository names the repository | approved |
| [github.com/frederikbeimgraben/spezi:000048](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000048_upstream-copy.md) | The rules of a different repository are an unchanged copy | approved |
| [github.com/frederikbeimgraben/spezi:000049](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000049_upstream-applies.md) | Each rule of a different repository applies unless a project rule replaces it | approved |
| [github.com/frederikbeimgraben/spezi:000050](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000050_no-contradiction.md) | A rule of the project does not contradict a rule of a different repository | approved |
| [github.com/frederikbeimgraben/spezi:000082](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000082_lock-file.md) | spezi.lock holds the commit and the hash of each copy | approved |
| [github.com/frederikbeimgraben/spezi:000092](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000092_transitive-copy.md) | A copy brings the upstreams of its repository | approved |
| [github.com/frederikbeimgraben/spezi:000154](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000154_same-repo-number.md) | A reference to a rule of the same repository is the number | approved |
| [github.com/frederikbeimgraben/spezi:000155](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000155_short-form.md) | Code, front matter and spec text use the short form | approved |
| [github.com/frederikbeimgraben/spezi:000156](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000156_reference-in-force.md) | A reference names a rule in force | approved |
| [github.com/frederikbeimgraben/spezi:000157](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000157_include-limits.md) | include limits the copy to its folders | approved |
| [github.com/frederikbeimgraben/spezi:000158](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000158_include-folder-form.md) | A folder of include is a path of kebab-case folders | approved |
| [github.com/frederikbeimgraben/spezi:000159](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000159_own-left-out.md) | A copy leaves out the own folders of its repository | approved |
| [github.com/frederikbeimgraben/spezi:000160](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000160_include-wins.md) | include wins over own | approved |
| [github.com/frederikbeimgraben/spezi:000161](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000161_no-hidden-folders.md) | A copy leaves out the hidden folders | approved |
| [github.com/frederikbeimgraben/spezi:000162](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000162_migrated-copy.md) | A copy of an older kit holds the migrated rules | approved |
| [github.com/frederikbeimgraben/spezi:000163](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000163_copy-not-by-hand.md) | Nobody changes a file of a copy by hand | approved |
| [github.com/frederikbeimgraben/spezi:000164](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000164_copy-commands.md) | Only these commands change a copy | approved |
| [github.com/frederikbeimgraben/spezi:000165](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000165_gitattributes-line.md) | gitattributes keeps the line ends of the copies | approved |
| [github.com/frederikbeimgraben/spezi:000166](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000166_install-adds-line.md) | spezi install adds the line to gitattributes | approved |
| [github.com/frederikbeimgraben/spezi:000167](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000167_keep-line.md) | No command removes the line of gitattributes | approved |
| [github.com/frederikbeimgraben/spezi:000168](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000168_replace-upstream-rule.md) | A project rule replaces a rule of a copy that must not apply | approved |
| [github.com/frederikbeimgraben/spezi:000169](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000169_drop-with-decision.md) | A decision spec drops a rule of a copy | approved |
| [github.com/frederikbeimgraben/spezi:000170](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000170_no-reference-to-replaced.md) | A reference does not point to a replaced rule | approved |
| [github.com/frederikbeimgraben/spezi:000171](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000171_report-contradiction.md) | An agent reports a contradiction to the owner | approved |
| [github.com/frederikbeimgraben/spezi:000172](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000172_ref-form.md) | ref names a tag, a branch or a commit | approved |
| [github.com/frederikbeimgraben/spezi:000173](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000173_lock-writers.md) | Only six commands write spezi.lock | approved |
| [github.com/frederikbeimgraben/spezi:000174](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000174_lock-not-by-hand.md) | Nobody changes spezi.lock by hand | approved |
| [github.com/frederikbeimgraben/spezi:000175](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000175_lock-check.md) | spezi check finds a lock that does not agree | approved |
| [github.com/frederikbeimgraben/spezi:000176](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000176_transitive-cases.md) | Each repository of transitive gets a copy or a skip | approved |
| [github.com/frederikbeimgraben/spezi:000177](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000177_direct-copy-lock.md) | The copy of a direct upstream holds its spezi.lock | approved |
| [github.com/frederikbeimgraben/spezi:000178](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000178_transitive-no-lock.md) | The copy of a transitive upstream holds no spezi.lock | approved |
| [github.com/frederikbeimgraben/spezi:000179](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000179_include-union.md) | One commit of a transitive upstream gives the union of include | approved |
| [github.com/frederikbeimgraben/spezi:000180](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000180_commit-conflict.md) | Two commits of a transitive upstream are an error | approved |
| [github.com/frederikbeimgraben/spezi:000181](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000181_direct-table-wins.md) | A direct table removes the conflict of two commits | approved |
| [github.com/frederikbeimgraben/spezi:000182](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000182_transitive-same-rules.md) | A copy of a transitive upstream follows the copy rules | approved |
| [github.com/frederikbeimgraben/spezi:000183](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/references/000183_transitive-commands.md) | Only init, add and update change transitive | approved |
| [github.com/frederikbeimgraben/spezi:000033](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000033_whole-structure.md) | A structure spec has fixed sections | approved |
| [github.com/frederikbeimgraben/spezi:000034](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000034_mermaid-diagram.md) | The diagram is one Mermaid block of a fixed type | approved |
| [github.com/frederikbeimgraben/spezi:000035](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000035_elements-table.md) | Each element of the diagram has a row in the element table | approved |
| [github.com/frederikbeimgraben/spezi:000036](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000036_element-path.md) | An element names the code that holds it | approved |
| [github.com/frederikbeimgraben/spezi:000037](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000037_diagram-size.md) | A diagram has at most 25 elements | approved |
| [github.com/frederikbeimgraben/spezi:000038](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000038_diagram-follows-code.md) | A change of the structure changes the diagram | approved |
| [github.com/frederikbeimgraben/spezi:000039](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000039_structures-key.md) | A rule names the structures that it uses | approved |
| [github.com/frederikbeimgraben/spezi:000184](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000184_one-structure.md) | A structure spec shows one structure | approved |
| [github.com/frederikbeimgraben/spezi:000185](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000185_structure-in-one-spec.md) | One structure is in one structure spec | approved |
| [github.com/frederikbeimgraben/spezi:000186](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000186_binding-property.md) | A structure spec names the property that binds the code | approved |
| [github.com/frederikbeimgraben/spezi:000187](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000187_diagram-type.md) | The first line of the diagram names its type | approved |
| [github.com/frederikbeimgraben/spezi:000188](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000188_no-styles.md) | The diagram holds no styles | approved |
| [github.com/frederikbeimgraben/spezi:000189](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000189_row-name.md) | A row names one element with its name in the diagram | approved |
| [github.com/frederikbeimgraben/spezi:000190](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000190_row-for-each-element.md) | Each element of the diagram has a row | approved |
| [github.com/frederikbeimgraben/spezi:000191](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000191_meaning-sentence.md) | Meaning tells in one sentence what the element is | approved |
| [github.com/frederikbeimgraben/spezi:000192](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000192_path-exists.md) | The path of an element exists | approved |
| [github.com/frederikbeimgraben/spezi:000193](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000193_path-dash.md) | An element without code has the path - | approved |
| [github.com/frederikbeimgraben/spezi:000194](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000194_paths-in-implementation.md) | A structure spec lists its element paths in implementation | approved |
| [github.com/frederikbeimgraben/spezi:000195](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000195_diagram-shows-code.md) | A diagram shows the code as it is | approved |
| [github.com/frederikbeimgraben/spezi:000196](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000196_planned-structure.md) | A planned structure is a draft without implementation | approved |
| [github.com/frederikbeimgraben/spezi:000197](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000197_no-empty-structures.md) | A spec without a structure has no key structures | approved |
| [github.com/frederikbeimgraben/spezi:000198](.upstream/github.com/frederikbeimgraben/spezi/conventions/specs/structures/000198_structures-in-force.md) | Each entry of structures is in force | approved |
| [github.com/frederikbeimgraben/spezi:000041](.upstream/github.com/frederikbeimgraben/spezi/structures/specs/lifecycle/000041_status-life-cycle.md) | The status of a spec moves from draft to approved, replaced or removed | approved |
| [github.com/frederikbeimgraben/spezi:000040](.upstream/github.com/frederikbeimgraben/spezi/structures/specs/model/000040_spec-model.md) | A spec has a front matter, a body and links to other specs | approved |
| [github.com/frederikbeimgraben/spezi:000001](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000001_precedence.md) | A spec wins over other guidance | approved |
| [github.com/frederikbeimgraben/spezi:000002](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000002_spec-first.md) | A change request starts as a spec | approved |
| [github.com/frederikbeimgraben/spezi:000003](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000003_change-process.md) | A change goes through a pull request | approved |
| [github.com/frederikbeimgraben/spezi:000202](.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/000202_tell-the-owner.md) | An agent tells the owner when code and a spec do not agree | approved |
