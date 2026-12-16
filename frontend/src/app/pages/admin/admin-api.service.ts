/**
 * Admin config API client (against the admin section of the HTTP API).
 *
 * In mock mode (`USE_MOCK_API`) an in-memory store serves the UIs. In real mode the
 * exact REST calls go out. Branding/site-config uses the local `/api/admin/site-config`
 * path, which is not part of the API spec.
 */
import {
  DEFAULT_STATUS_LISTS,
  type StatusDef,
  type StatusList,
  type StatusListKind,
} from '@core/api/statuses.service';
import { HttpClient, type HttpContext, HttpParams } from '@angular/common/http';
import { searchWords, textsMatch } from './list-search';
import { skipLoading } from '@stupa-makers/ui-kit';
import { Injectable, inject, signal } from '@angular/core';
import { type Observable, forkJoin, map, of, switchMap, throwError } from 'rxjs';
import {
  MEETING_TEAM_FEATURES,
  meetingSettingsOf,
  roleRow,
  teamRow,
  type RoleWire,
  type TeamMeetingSettingsWire,
  type TeamMemberWire,
  type TeamWire,
} from './admin-team-wire';
import { API_BASE_URL, USE_MOCK_API } from '@core/api/api.config';
import { I18nService } from '@core/i18n/i18n.service';
import { mapDiff } from '@core/api/mappers';
import type { I18nMap, Page, Uuid } from '@core/api/models';
import type { FormFieldDef, FormRule } from '@core/api/models';
import {
  BACKUP_RESTORE_CONFIRMATION,
  type AdminPrincipal,
  type MergePreview,
  type MergeResult,
  type PrincipalFilters,
  type RevokePreview,
  type RevokeRequest,
  type RevokeResult,
  type Backup,
  type BackupList,
  type ApplicationTypeCreateBody,
  type ApplicationTypeFull,
  type SignatureRow,
  type ApplicationTypeGroupBody,
  type ApplicationTypeGroupFull,
  type ApplicationTypeUpdateBody,
  type AuditActor,
  type AuditEntry,
  type AuditChainCheck,
  type AuditRevertResult,
  type AuditVerification,
  type ConfigRevision,
  type ConfigRevisionDiff,
  type ConfigRevisionDiffWire,
  type NotificationSettings,
  type GuestSettings,
  type GremiumDefaults,
  type MeetingPeriods,
  type MeetingSettings,
  type FeatureSwitches,
  type HelpSettings,
  type LinkHostsSettings,
  type PaperlessConnection,
  type PaperlessConnectionIn,
  type PaperlessImportState,
  type PaperlessTag,
  type PaperlessTestResult,
  type LoginSettings,
  type AuditPage,
  type Branding,
  type PdfAsset,
  type PdfSlot,
  type CdLogoSlot,
  type CdVariant,
  type CdVariantCreateBody,
  type CdVariantLogo,
  type CdVariantOption,
  type CdVariantUpdateBody,
  type FlowGraph,
  type FormDraft,
  type FormOverviewItem,
  type FormStatus,
  type Gremium,
  type GremiumCreateBody,
  type GremiumPublicPreview,
  type GremiumMembership,
  type GremiumMembershipMapping,
  type GremiumMembershipMappingBody,
  type GremiumRoleMapping,
  type GremiumRoleMappingBody,
  type ErasureRequest,
  type PrincipalErasure,
  type ErasureStatus,
  type PrivacySettings,
  type GremiumRole,
  type GremiumUpdateBody,
  type GroupMapping,
  type GroupMappingBody,
  type MailPreview,
  type MailPreviewPayload,
  type MailTemplate,
  type MailTemplateUpsertBody,
  type OAuthGrantAdmin,
  type OAuthGrantQuery,
  type Role,
  type SiteConfig,
  type StatusListBody,
  type WebhookCatalogEvent,
  type WebhookConfig,
  type WebhookDeliveryStatus,
} from './admin.models';
import {
  MOCK_REVOKE_PRINCIPAL,
  mockApplyRevoke,
  mockHasAccess,
  mockMatchesFilters,
  mockRevokeExtras,
  mockRevokePreview,
  type RevokeMockStore,
} from './admin-revoke.mock';
import {
  MOCK_APP_TYPES,
  MOCK_APP_TYPE_GROUPS,
  MOCK_AUDIT_ACTORS,
  MOCK_AUDIT_ENTRIES,
  MOCK_AUDIT_VERIFICATION,
  MOCK_BACKUPS,
  MOCK_BRANDING,
  MOCK_CD_VARIANTS,
  MOCK_ERASURES,
  MOCK_FLOW,
  MOCK_FORM_DRAFTS,
  MOCK_FORMS,
  MOCK_GREMIEN,
  MOCK_GREMIUM_MAIL_RECIPIENTS,
  MOCK_GREMIUM_MEMBERSHIP_MAPPINGS,
  MOCK_GREMIUM_MEMBERSHIPS,
  MOCK_GREMIUM_ROLE_MAPPINGS,
  MOCK_GREMIUM_ROLES,
  MOCK_GREMIUM_STUPA_ID,
  MOCK_GROUP_MAPPINGS,
  MOCK_GUEST_SETTINGS,
  MOCK_GREMIUM_DEFAULTS,
  MOCK_MEETING_PERIODS,
  MOCK_MEETING_SETTINGS,
  MOCK_FEATURES,
  MOCK_HELP,
  MOCK_PAPERLESS,
  MOCK_PAPERLESS_IMPORT,
  MOCK_PAPERLESS_TAGS,
  MOCK_LOGIN_SETTINGS,
  MOCK_MAIL_TEMPLATES,
  MOCK_PERMISSIONS,
  MOCK_PRINCIPALS,
  mockMergePreview,
  MOCK_ROLES,
  MOCK_SITE_REVISIONS,
  MOCK_WEBHOOK_CATALOG,
  MOCK_WEBHOOK_STATUS,
  MOCK_WEBHOOKS,
  type MockRow,
} from './admin.mock';

/** Backend JSON-schema export (`export_json_schemas`). */
export type ConfigSchemas = Record<string, Record<string, unknown>>;

/** Application type as a selection source (id + display name). */
export interface ApplicationTypeOption {
  readonly id: Uuid;
  readonly name: string;
}

/** Raw shape of `GET /admin/application-types` (`ApplicationTypeOut`). */
interface ApplicationTypeOutWire {
  readonly id: Uuid;
  readonly nameI18n?: Record<string, string> | null;
  readonly gremiumId?: Uuid | null;
  readonly hasBudget?: boolean;
  readonly signatureRows?: readonly SignatureRow[];
  readonly attachmentRequired?: boolean;
  readonly retentionMonths?: number | null;
  readonly activeFormVersionId?: Uuid | null;
  readonly activeFormVersion?: number | null;
  readonly groupId?: Uuid | null;
  readonly position?: number;
  readonly public?: boolean;
  readonly teamIds?: readonly Uuid[];
}

/** Raw shape of `ApplicationTypeGroupOut`. */
interface ApplicationTypeGroupOutWire {
  readonly id: Uuid;
  readonly nameI18n?: Record<string, string> | null;
  readonly textI18n?: Record<string, string> | null;
  readonly position?: number;
}

function mapTypeFull(t: ApplicationTypeOutWire): ApplicationTypeFull {
  return {
    id: t.id,
    name: (t.nameI18n ?? {}) as I18nMap,
    gremiumId: t.gremiumId ?? null,
    hasBudget: t.hasBudget ?? false,
    signatureRows: t.signatureRows ?? [],
    attachmentRequired: t.attachmentRequired ?? false,
    retentionMonths: t.retentionMonths ?? null,
    activeFormVersionId: t.activeFormVersionId ?? null,
    activeFormVersion: t.activeFormVersion ?? null,
    groupId: t.groupId ?? null,
    position: t.position ?? 0,
    public: t.public ?? true,
    teamIds: t.teamIds ?? [],
  };
}

function mapTypeGroup(g: ApplicationTypeGroupOutWire): ApplicationTypeGroupFull {
  return {
    id: g.id,
    name: (g.nameI18n ?? {}) as I18nMap,
    text: (g.textI18n ?? {}) as I18nMap,
    position: g.position ?? 0,
  };
}

/** The mock order of the admin list: by position, as the server sends it. */
function byPosition<T extends { readonly position?: number }>(rows: readonly T[]): readonly T[] {
  return [...rows].sort((a, b) => (a.position ?? 0) - (b.position ?? 0));
}

/** Swap a row with its neighbour and number the list again, as the server does. */
function swapPositions<T extends { readonly id: Uuid; readonly position?: number }>(
  rows: readonly T[],
  id: Uuid,
  by: -1 | 1,
): readonly T[] {
  const list = byPosition(rows);
  const at = list.findIndex((r) => r.id === id);
  const to = at + by;
  if (at < 0 || to < 0 || to >= list.length) return list;
  const pick = (i: number): T => (i === at ? list[to] : i === to ? list[at] : list[i]);
  return list.map((_, i) => ({ ...pick(i), position: i }));
}

/**
 * The mock store after a change of the types or the groups of Antragsarten. One merge for
 * every mock write of this feature keeps the writes in one place.
 */
function mockStore<T extends object>(store: T, patch: Partial<T>): void {
  Object.assign(store, patch);
}

/**
 * The API calls of the admin area. In mock mode an in-memory store answers them. One store
 * per service instance is enough for the UI and the tests.
 */
@Injectable({ providedIn: 'root' })
export class AdminApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);
  private readonly mock = inject(USE_MOCK_API);
  /**
   * The public `/application-types` route resolves its i18n name server-side, so the active
   * UI locale must travel with the request.
   */
  private readonly i18n = inject(I18nService);

  private readonly store = mockTable({
    gremien: structuredCopy(MOCK_GREMIEN),
    appTypes: structuredCopy(MOCK_APP_TYPES),
    appTypeGroups: structuredCopy(MOCK_APP_TYPE_GROUPS),
    formDrafts: structuredCopy(MOCK_FORM_DRAFTS) as Record<string, FormDraft>,
    flow: structuredCopy(MOCK_FLOW) as FlowGraph,
    gremiumRoles: structuredCopy(MOCK_GREMIUM_ROLES),
    groupMappings: structuredCopy(MOCK_GROUP_MAPPINGS),
    membershipMappings: structuredCopy(MOCK_GREMIUM_MEMBERSHIP_MAPPINGS),
    roleMappings: structuredCopy(MOCK_GREMIUM_ROLE_MAPPINGS),
    mailRecipients: structuredCopy(MOCK_GREMIUM_MAIL_RECIPIENTS),
    guestSettings: structuredCopy(MOCK_GUEST_SETTINGS) as GuestSettings,
    meetingSettings: structuredCopy(MOCK_MEETING_SETTINGS) as MeetingSettings,
    meetingPeriods: structuredCopy(MOCK_MEETING_PERIODS) as MeetingPeriods,
    gremiumDefaults: structuredCopy(MOCK_GREMIUM_DEFAULTS) as GremiumDefaults,
    loginSettings: structuredCopy(MOCK_LOGIN_SETTINGS) as LoginSettings,
    help: structuredCopy(MOCK_HELP) as HelpSettings,
    cdVariants: structuredCopy(MOCK_CD_VARIANTS) as CdVariant[],
    mailTemplates: structuredCopy(MOCK_MAIL_TEMPLATES) as MailTemplate[],
    erasures: structuredCopy(MOCK_ERASURES) as ErasureRequest[],
    audit: structuredCopy(MOCK_AUDIT_ENTRIES) as AuditEntry[],
    auditVerification: structuredCopy(MOCK_AUDIT_VERIFICATION) as AuditVerification | null,
    backups: [...MOCK_BACKUPS] as Backup[],
    privacySettings: <PrivacySettings>{ defaultRetentionMonths: 24 },
    webhooks: structuredCopy(MOCK_WEBHOOKS),
    roles: structuredCopy(MOCK_ROLES),
    principals: structuredCopy([...MOCK_PRINCIPALS, MOCK_REVOKE_PRINCIPAL]),
    /** "Rechte entziehen": the Gremien cleared per person, the pool and delegations. */
    revoked: {} as Record<Uuid, Uuid[]>,
    revokeExtras: mockRevokeExtras(),
    oauthGrants: structuredCopy(MOCK_OAUTH_GRANTS),
    site: <SiteConfig>{
      version: 1,
      branding: structuredCopy(MOCK_BRANDING),
    },
  });

  configSchemas(): Observable<ConfigSchemas> {
    if (this.mock) return of(MOCK_CONFIG_SCHEMAS);
    return this.http.get<ConfigSchemas>(`${this.base}/admin/config-schemas`);
  }

  /** `quiet` = the gremien page shows its own loading indicator (no overlay). */
  listGremien(opts: { quiet?: boolean } = {}): Observable<Gremium[]> {
    if (this.mock) {
      return of(
        structuredCopy(this.store.gremien).map((g) => ({
          ...g,
          memberCount: new Set(
            MOCK_GREMIUM_MEMBERSHIPS.filter((m) => m.gremiumId === g.id).map((m) => m.principalId),
          ).size,
          roleCount: this.store.gremiumRoles.filter((r) => r.gremiumId === g.id).length,
        })),
      );
    }
    return this.teamRows(opts.quiet ? skipLoading() : undefined);
  }

  /**
   * The teams (`GET /teams`) as rows of the page, each with its meeting settings
   * (`GET /teams/{id}/meeting-settings`) when the team holds meetings.
   */
  private teamRows(context?: HttpContext): Observable<Gremium[]> {
    return this.http.get<readonly TeamWire[]>(`${this.base}/teams`, { context }).pipe(
      switchMap((teams) =>
        teams.length
          ? forkJoin(
              teams.map((t) =>
                t.features.includes('meetings')
                  ? this.http
                      .get<TeamMeetingSettingsWire>(`${this.base}/teams/${t.id}/meeting-settings`, { context })
                      .pipe(map((m) => teamRow(t, m)))
                  : of(teamRow(t, null)),
              ),
            )
          : of([]),
      ),
    );
  }

  /** The meeting settings of a body, for `PATCH /teams/{id}/meeting-settings`. */
  private saveTeamSettings(id: Uuid, body: GremiumUpdateBody): Observable<unknown> {
    const settings = meetingSettingsOf(body);
    return Object.keys(settings).length
      ? this.http.patch(`${this.base}/teams/${id}/meeting-settings`, settings)
      : of(null);
  }

  /**
   * Gremien master data as a dropdown source — GET `/teams`. Any logged-in principal
   * can call it. No admin right is necessary. Unlike {@link listGremien}
   * (the teams with their meeting settings), it also works for "create meeting" and for
   * budget, where the actor only holds a gremium role or `budget.*`.
   */
  listGremienOptions(): Observable<Gremium[]> {
    if (this.mock) return of(structuredCopy(this.store.gremien));
    return this.http
      .get<readonly TeamWire[]>(`${this.base}/teams`)
      .pipe(map((teams) => teams.map((t) => teamRow(t, null))));
  }

  /** POST /teams, then PATCH its meeting settings — create a gremium (P `admin.teams`). */
  createGremium(body: GremiumCreateBody): Observable<Gremium> {
    if (this.mock) {
      const created: Gremium = { id: `g-${this.store.gremien.length + 1}`, allowVoteDelegation: false, ...body };
      this.store.gremien.push(mockRow(created));
      this.store.gremiumRoles = [
        ...this.store.gremiumRoles,
        ...MOCK_GREMIUM_ROLES.filter((r) => r.gremiumId === MOCK_GREMIUM_STUPA_ID && r.forced).map((r) => ({
          ...mockTable(r),
          id: `${created.id}-${r.key}`,
          gremiumId: created.id,
        })),
      ];
      return of(structuredCopy(created));
    }
    return this.http
      .post<{ team: TeamWire }>(`${this.base}/teams`, {
        name: body.name,
        parentId: null,
        features: MEETING_TEAM_FEATURES,
        defaultLang: body.defaultLang,
        cdVariantId: body.cdVariantId,
      })
      .pipe(
        switchMap(({ team }) =>
          this.saveTeamSettings(team.id, body).pipe(map(() => ({ ...teamRow(team, null), ...body }))),
        ),
      );
  }

  /** PATCH /teams/{id} and its meeting settings — edit a gremium (P `admin.teams`). */
  updateGremium(id: Uuid, body: GremiumUpdateBody): Observable<Gremium> {
    if (this.mock) {
      const row = this.store.gremien.find((g) => g.id === id);
      if (row) Object.assign(row, body);
      return of(structuredCopy(row ?? this.store.gremien[0]));
    }
    const team: Record<string, unknown> = {};
    if (body.name !== undefined) team['name'] = body.name;
    if (body.defaultLang !== undefined) team['defaultLang'] = body.defaultLang;
    if (body.cdVariantId !== undefined) team['cdVariantId'] = body.cdVariantId;
    const patch = Object.keys(team).length
      ? this.http.patch<{ team: TeamWire }>(`${this.base}/teams/${id}`, team).pipe(map((d) => d.team))
      : this.http.get<{ team: TeamWire }>(`${this.base}/teams/${id}`).pipe(map((d) => d.team));
    return patch.pipe(
      switchMap((t) => this.saveTeamSettings(id, body).pipe(map(() => ({ ...teamRow(t, null), ...body })))),
    );
  }

  deleteGremium(id: Uuid): Observable<void> {
    if (this.mock) {
      this.store.gremien = this.store.gremien.filter((g) => g.id !== id);
      return of(void 0);
    }
    return this.http.delete<void>(`${this.base}/teams/${id}`);
  }

  /** GET /teams/{id}/public-preview — what the switch to "public" publishes. */
  getGremiumPublicPreview(id: Uuid): Observable<GremiumPublicPreview> {
    if (this.mock) return of({ finalCount: 6, missingCount: 5 });
    return this.http.get<GremiumPublicPreview>(`${this.base}/teams/${id}/public-preview`, {
      context: skipLoading(),
    });
  }

  /** GET /teams/{id}/mail-recipients — extra protocol recipients. */
  getGremiumMailRecipients(id: Uuid): Observable<{ recipients: string[] }> {
    if (this.mock) return of({ recipients: [...(this.store.mailRecipients[id] ?? [])] });
    return this.http.get<{ recipients: string[] }>(`${this.base}/teams/${id}/mail-recipients`);
  }

  /** PUT /teams/{id}/mail-recipients — replace extra recipients (idempotent). */
  setGremiumMailRecipients(
    id: Uuid,
    recipients: readonly string[],
  ): Observable<{ recipients: string[] }> {
    if (this.mock) {
      this.store.mailRecipients[id] = [...recipients];
      return of({ recipients: [...recipients] });
    }
    return this.http.put<{ recipients: string[] }>(`${this.base}/teams/${id}/mail-recipients`, {
      recipients,
    });
  }

  /**
   * GET /admin/cd-variants — the variants with their title and footer logos.
   *
   * Every `/admin/cd-variants` route needs P `admin.cd_variants`. The page shows its own
   * loading indicator, so this GET opts out of the global overlay.
   */
  listCdVariants(): Observable<CdVariant[]> {
    if (this.mock) return of(structuredCopy(this.store.cdVariants));
    return this.http.get<CdVariant[]>(`${this.base}/admin/cd-variants`, {
      context: skipLoading(),
    });
  }

  /** POST /admin/cd-variants — 409 when the key already exists. */
  createCdVariant(body: CdVariantCreateBody): Observable<CdVariant> {
    return this.http.post<CdVariant>(`${this.base}/admin/cd-variants`, body);
  }

  /** PATCH /admin/cd-variants/{id} — name only. The key is immutable. */
  updateCdVariant(id: Uuid, body: CdVariantUpdateBody): Observable<CdVariant> {
    return this.http.patch<CdVariant>(`${this.base}/admin/cd-variants/${id}`, body);
  }

  /** DELETE /admin/cd-variants/{id} — 409 while a gremium still references it. */
  deleteCdVariant(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/admin/cd-variants/${id}`);
  }

  /** POST /admin/cd-variants/{id}/logos — multipart upload into a slot. */
  uploadCdVariantLogo(id: Uuid, slot: CdLogoSlot, file: File): Observable<CdVariantLogo> {
    const form = new FormData();
    form.append('slot', slot);
    form.append('file', file);
    return this.http.post<CdVariantLogo>(`${this.base}/admin/cd-variants/${id}/logos`, form);
  }

  /** PUT /admin/cd-variants/{id}/logos/order — full new order of ONE slot. */
  reorderCdVariantLogos(
    id: Uuid,
    slot: CdLogoSlot,
    logoIds: Uuid[],
  ): Observable<CdVariantLogo[]> {
    return this.http.put<CdVariantLogo[]>(`${this.base}/admin/cd-variants/${id}/logos/order`, {
      slot,
      logoIds,
    });
  }

  /** DELETE /admin/cd-variant-logos/{id} — an uploaded object goes with the entry. */
  deleteCdVariantLogo(logoId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/admin/cd-variant-logos/${logoId}`);
  }

  /** Download URL of an uploaded logo. The server always answers `attachment`. */
  cdVariantLogoFileUrl(logoId: Uuid): string {
    return `${this.base}/admin/cd-variant-logos/${logoId}/file`;
  }

  /** Inline image URL of a square logo, for the thumbnail. Other slots answer 404. */
  cdVariantSquareLogoUrl(logoId: Uuid): string {
    return `${this.base}/admin/cd-variant-logos/${logoId}/square`;
  }

  /**
   * GET /cd-variants — slim list (id, key, name) as the source of the gremium
   * dropdown. `admin.teams` is enough for it, `admin.cd_variants` is not needed.
   */
  listCdVariantOptions(): Observable<CdVariantOption[]> {
    if (this.mock) return of(mockTable(MOCK_CD_VARIANT_OPTIONS));
    return this.http.get<CdVariantOption[]>(`${this.base}/cd-variants`, {
      context: skipLoading(),
    });
  }

  listRoles(): Observable<Role[]> {
    if (this.mock) return of(structuredCopy(this.store.roles));
    return this.http.get<Role[]>(`${this.base}/admin/roles`);
  }

  /**
   * OIDC group → global role.
   *
   * There are three separate kinds of group mapping: group → global role, group → gremium
   * membership and group → gremium role. All need P(`admin.roles`). The backend
   * answers 409 for a duplicate, 404 for an unknown role or gremium, and 422 for a group
   * name with the reserved `vote:` prefix.
   */
  listGroupMappings(): Observable<GroupMapping[]> {
    if (this.mock) return of(structuredCopy(this.store.groupMappings));
    return this.http.get<GroupMapping[]>(`${this.base}/admin/group-mappings`);
  }
  createGroupMapping(body: GroupMappingBody): Observable<GroupMapping> {
    if (this.mock) return mockInsert(this.store.groupMappings, 'gm', body);
    return this.http.post<GroupMapping>(`${this.base}/admin/group-mappings`, body);
  }
  updateGroupMapping(id: Uuid, body: Partial<GroupMappingBody>): Observable<GroupMapping> {
    if (this.mock) return mockPatch(this.store.groupMappings, id, body);
    return this.http.patch<GroupMapping>(`${this.base}/admin/group-mappings/${id}`, body);
  }
  deleteGroupMapping(id: Uuid): Observable<void> {
    if (this.mock) return mockRemove(this.store.groupMappings, id);
    return this.http.delete<void>(`${this.base}/admin/group-mappings/${id}`);
  }

  /** OIDC group → gremium membership (default gremium role `member`). */
  listMembershipMappings(): Observable<GremiumMembershipMapping[]> {
    if (this.mock) return of(structuredCopy(this.store.membershipMappings));
    return this.http.get<GremiumMembershipMapping[]>(
      `${this.base}/admin/committee-membership-mappings`,
    );
  }
  createMembershipMapping(body: GremiumMembershipMappingBody): Observable<GremiumMembershipMapping> {
    if (this.mock) return mockInsert(this.store.membershipMappings, 'gmm', body);
    return this.http.post<GremiumMembershipMapping>(
      `${this.base}/admin/committee-membership-mappings`,
      body,
    );
  }
  updateMembershipMapping(
    id: Uuid,
    body: Partial<GremiumMembershipMappingBody>,
  ): Observable<GremiumMembershipMapping> {
    if (this.mock) return mockPatch(this.store.membershipMappings, id, body);
    return this.http.patch<GremiumMembershipMapping>(
      `${this.base}/admin/committee-membership-mappings/${id}`,
      body,
    );
  }
  deleteMembershipMapping(id: Uuid): Observable<void> {
    if (this.mock) return mockRemove(this.store.membershipMappings, id);
    return this.http.delete<void>(`${this.base}/admin/committee-membership-mappings/${id}`);
  }

  /**
   * OIDC group → role of one gremium. The role applies only to members of that
   * gremium. `gremiumId` in the answer is the gremium of the role.
   */
  listRoleMappings(): Observable<GremiumRoleMapping[]> {
    if (this.mock) return of(structuredCopy(this.store.roleMappings));
    return this.http.get<GremiumRoleMapping[]>(`${this.base}/admin/committee-role-mappings`);
  }
  createRoleMapping(body: GremiumRoleMappingBody): Observable<GremiumRoleMapping> {
    if (this.mock) {
      return mockInsert(this.store.roleMappings, 'grm', {
        ...body,
        gremiumId: this.mockRoleGremium(body.gremiumRoleId),
      });
    }
    return this.http.post<GremiumRoleMapping>(`${this.base}/admin/committee-role-mappings`, body);
  }
  updateRoleMapping(
    id: Uuid,
    body: Partial<GremiumRoleMappingBody>,
  ): Observable<GremiumRoleMapping> {
    if (this.mock) {
      const patch: Partial<GremiumRoleMapping> = body.gremiumRoleId
        ? { ...body, gremiumId: this.mockRoleGremium(body.gremiumRoleId) }
        : { ...body };
      return mockPatch(this.store.roleMappings, id, patch);
    }
    return this.http.patch<GremiumRoleMapping>(
      `${this.base}/admin/committee-role-mappings/${id}`,
      body,
    );
  }
  deleteRoleMapping(id: Uuid): Observable<void> {
    if (this.mock) return mockRemove(this.store.roleMappings, id);
    return this.http.delete<void>(`${this.base}/admin/committee-role-mappings/${id}`);
  }

  /** The gremium of a gremium role in the mock store (empty for an unknown role). */
  private mockRoleGremium(roleId: Uuid): Uuid {
    return this.store.gremiumRoles.find((r) => r.id === roleId)?.gremiumId ?? '';
  }

  listMailTemplates(): Observable<MailTemplate[]> {
    if (this.mock) return of(structuredCopy(this.store.mailTemplates));
    return this.http.get<MailTemplate[]>(`${this.base}/admin/mail-templates`);
  }
  /** Create/update an override by key — also for builtin defaults. */
  upsertMailTemplate(body: MailTemplateUpsertBody): Observable<MailTemplate> {
    if (this.mock) {
      const cur = this.store.mailTemplates.find((t) => t.key === body.key);
      const saved: MailTemplate = {
        id: cur?.id ?? `mt-${body.key}`,
        key: body.key,
        subjectI18n: { ...body.subjectI18n },
        bodyI18n: { ...body.bodyI18n },
        bodyHtmlI18n: { ...body.bodyHtmlI18n },
        placeholders: { ...(cur?.placeholders ?? {}) },
        source: 'override',
      };
      this.store.mailTemplates = this.store.mailTemplates.map((t) => (t.key === body.key ? saved : t));
      return of(structuredCopy(saved));
    }
    return this.http.put<MailTemplate>(`${this.base}/admin/mail-templates`, body);
  }
  /** Delete an override → restore the builtin default. */
  resetMailTemplate(key: string): Observable<MailTemplate> {
    if (this.mock) {
      const builtin = MOCK_MAIL_TEMPLATES.find((t) => t.key === key) ?? MOCK_MAIL_TEMPLATES[0];
      const reset: MailTemplate = { ...structuredCopy(builtin), id: null, source: 'builtin' };
      this.store.mailTemplates = this.store.mailTemplates.map((t) => (t.key === key ? reset : t));
      return of(structuredCopy(reset));
    }
    return this.http.delete<MailTemplate>(
      `${this.base}/admin/mail-templates/by-key/${encodeURIComponent(key)}`,
    );
  }
  /** Preview from the editor draft (no id). */
  previewMailPayload(body: MailPreviewPayload): Observable<MailPreview> {
    if (this.mock) {
      const fill = (text: string | undefined): string =>
        (text ?? '').replace(/\{\{\s*(\w+)\s*\}\}/g, (_, k: string) => String(body.context[k] ?? ''));
      const html = fill(body.bodyHtmlI18n[body.lang]);
      return of({
        subject: fill(body.subjectI18n[body.lang]),
        text: fill(body.bodyI18n[body.lang]),
        html: html || null,
        lang: body.lang,
      });
    }
    return this.http.post<MailPreview>(`${this.base}/admin/mail-templates/preview`, body);
  }

  /**
   * Application types (id + name) as a selection source for the form/flow builders.
   * It uses the public `/application-types` page. A `form.configure` principal also
   * gets the inactive types there. Mock mode returns a small stub list.
   *
   * `lang` is mandatory. This route resolves the i18n map of the type name
   * SERVER-side and returns one string, so there is nothing left to resolve here.
   * The parameter defaults to German on the server, which showed German type names
   * in an English admin UI. {@link listForms} reads `/admin/application-types`,
   * which keeps the map and resolves it client-side, and needs no `lang`.
   */
  listApplicationTypes(): Observable<ApplicationTypeOption[]> {
    if (this.mock) return of(mockTable(MOCK_APP_TYPE_OPTIONS));
    const params = new HttpParams().set('lang', this.i18n.uiLocale());
    return this.http
      .get<{ items: ApplicationTypeOption[] }>(`${this.base}/application-types`, { params })
      .pipe(map((page) => page.items.map((t) => ({ id: t.id, name: t.name }))));
  }

  /**
   * Overview of active forms: name/gremium/status/version.
   *
   * `/admin/application-types` returns `ApplicationTypeOut`, not the FE view, so the rows are
   * mapped instead of cast; after a raw cast the table shows an empty name and `status.undefined`.
   */
  listForms(): Observable<FormOverviewItem[]> {
    if (this.mock) return of(mockTable(MOCK_FORMS));
    return this.http
      .get<ApplicationTypeOutWire[]>(`${this.base}/admin/application-types`)
      .pipe(
        map((list) =>
          list.map((t) => ({
            id: t.id,
            name: t.nameI18n ?? {},
            gremiumId: t.gremiumId ?? null,
            status: (t.activeFormVersionId ? 'active' : 'draft') as FormStatus,
            version: 0,
          })),
        ),
      );
  }

  /** Change a role's permissions — PATCH /admin/roles/{id} (`permissions`). */
  saveRolePermissions(roleId: Uuid, permissions: string[]): Observable<Role> {
    if (this.mock) {
      const idx = this.store.roles.findIndex((r) => r.id === roleId);
      if (idx >= 0) this.store.roles[idx] = { ...this.store.roles[idx], permissions: [...permissions] };
      return of(structuredCopy(this.store.roles[idx] ?? this.store.roles[0]));
    }
    return this.http.patch<Role>(`${this.base}/admin/roles/${roleId}`, { permissions });
  }

  /** Rename a role — change the display name (`label`). The key stays unchanged. */
  renameRole(roleId: Uuid, label: I18nMap): Observable<Role> {
    if (this.mock) {
      const idx = this.store.roles.findIndex((r) => r.id === roleId);
      if (idx >= 0) this.store.roles[idx] = { ...this.store.roles[idx], label: { ...label } };
      return of(structuredCopy(this.store.roles[idx] ?? this.store.roles[0]));
    }
    return this.http.patch<Role>(`${this.base}/admin/roles/${roleId}`, { label });
  }

  /** Create a global role — POST /admin/roles (`RoleCreate`). */
  createRole(body: { key: string; label: I18nMap; permissions?: string[] }): Observable<Role> {
    if (this.mock) {
      const role: Role = {
        id: `role-${this.store.roles.length + 1}`,
        key: body.key,
        label: { ...body.label },
        permissions: [...(body.permissions ?? [])],
      };
      this.store.roles.push(mockRow(role));
      return of(structuredCopy(role));
    }
    return this.http.post<Role>(`${this.base}/admin/roles`, body);
  }

  /** Activate/deactivate a user — PATCH /admin/principals/{id}. */
  setPrincipalActive(principalId: Uuid, active: boolean): Observable<AdminPrincipal> {
    if (this.mock) {
      const p = this.store.principals.find((x) => x.id === principalId);
      if (p) p.active = active;
      return of(structuredCopy(p ?? this.store.principals[0]));
    }
    return this.http.patch<AdminPrincipal>(`${this.base}/admin/principals/${principalId}`, { active });
  }

  /**
   * What a merge of the (old) account `sourceId` into `targetId` would do —
   * GET /admin/principals/{id}/merge-preview?targetId=. Needs `admin.users.merge`.
   */
  previewPrincipalMerge(sourceId: Uuid, targetId: Uuid): Observable<MergePreview> {
    if (this.mock) {
      const preview = mockMergePreview(this.store.principals, sourceId, targetId);
      return preview ? of(preview) : throwError(() => ({ status: 404 }));
    }
    const params = new HttpParams().set('targetId', targetId);
    return this.http.get<MergePreview>(
      `${this.base}/admin/principals/${sourceId}/merge-preview`,
      { params },
    );
  }

  /**
   * Merge the (old) account `sourceId` into `targetId` — POST /admin/principals/{id}/merge.
   * A real conflict answers 409 `merge_conflict`; nothing changes then.
   */
  mergePrincipal(sourceId: Uuid, targetId: Uuid): Observable<MergeResult> {
    if (this.mock) {
      const preview = mockMergePreview(this.store.principals, sourceId, targetId);
      if (!preview) return throwError(() => ({ status: 404 }));
      if (!preview.canMerge) {
        return throwError(() => ({
          status: 409,
          error: {
            code: 'merge_conflict',
            errors: preview.conflicts.map((c) => ({ field: c.kind, msg: c.label ?? '' })),
          },
        }));
      }
      const mergedAt = new Date().toISOString();
      const source = this.store.principals.find((x) => x.id === sourceId)!;
      source.mergedIntoId = targetId;
      source.mergedIntoName = preview.target.displayName;
      source.mergedAt = mergedAt;
      source.active = false;
      return of({
        source: preview.source,
        target: preview.target,
        areas: preview.areas,
        mergedAt,
      });
    }
    return this.http.post<MergeResult>(`${this.base}/admin/principals/${sourceId}/merge`, {
      targetId,
    });
  }

  /** Delete a role — DELETE /admin/roles/{id} (admin/member protected server-side). */
  deleteRole(roleId: Uuid): Observable<void> {
    if (this.mock) {
      this.store.roles = this.store.roles.filter((r) => r.id !== roleId);
      return of(void 0);
    }
    return this.http.delete<void>(`${this.base}/admin/roles/${roleId}`);
  }

  /** Catalog of selectable permission keys (GET /admin/permissions). */
  listPermissions(): Observable<string[]> {
    if (this.mock) return of([...MOCK_PERMISSIONS]);
    return this.http.get<string[]>(`${this.base}/admin/permissions`);
  }

  /**
   * List/search users (OIDC principals) — GET /admin/principals?q=. `filters` adds the
   * user-list filters (`lastLoginBefore`, `includeNever`, `hasGroups`).
   */
  listPrincipals(query?: string, filters?: PrincipalFilters): Observable<AdminPrincipal[]> {
    if (this.mock) {
      const q = (query ?? '').trim().toLowerCase();
      const hit = (p: AdminPrincipal) =>
        (!q ||
          p.sub.toLowerCase().includes(q) ||
          (p.email ?? '').toLowerCase().includes(q) ||
          (p.displayName ?? '').toLowerCase().includes(q)) &&
        mockMatchesFilters(p, filters);
      const store = this.revokeStore();
      return of(
        structuredCopy(this.store.principals.filter(hit)).map((p) => ({
          ...p,
          hasAccess: mockHasAccess(store, p),
        })),
      );
    }
    const params = withParams(new HttpParams(), [
      ['q', query || null],
      ['lastLoginBefore', filters?.lastLoginBefore || null],
      ['includeNever', filters?.includeNever ? 'true' : null],
      ['hasGroups', filters?.hasGroups != null ? String(filters.hasGroups) : null],
    ]);
    return this.http.get<AdminPrincipal[]>(`${this.base}/admin/principals`, { params });
  }

  /** The parts of the mock store that "Rechte entziehen" reads and writes. */
  private revokeStore(): RevokeMockStore {
    return {
      principals: this.store.principals,
      gremien: this.store.gremien,
      gremiumRoles: this.store.gremiumRoles,
      roles: this.store.roles,
      groupMappings: this.store.groupMappings,
      membershipMappings: this.store.membershipMappings,
      roleMappings: this.store.roleMappings,
      memberships: MOCK_GREMIUM_MEMBERSHIPS,
      revoked: this.store.revoked,
      extras: this.store.revokeExtras,
    };
  }

  /**
   * What the person has, per Gremium and per global role — GET
   * /admin/principals/{id}/revoke-preview. Needs `admin.users.revoke_groups`.
   */
  previewPrincipalRevoke(principalId: Uuid): Observable<RevokePreview> {
    if (this.mock) {
      const preview = mockRevokePreview(this.revokeStore(), principalId, null);
      return preview ? of(preview) : throwError(() => ({ status: 404 }));
    }
    return this.http.get<RevokePreview>(`${this.base}/admin/principals/${principalId}/revoke-preview`);
  }

  /**
   * Clear the selected Gremien and remove the selected global roles — POST
   * /admin/principals/{id}/revoke. A shared SSO group that also leads to an entry that is
   * not selected answers 422 `revoke_incomplete`; the own account 409.
   */
  revokePrincipal(principalId: Uuid, body: RevokeRequest): Observable<RevokeResult> {
    if (this.mock) {
      const out = mockApplyRevoke(this.revokeStore(), principalId, body, null);
      return 'status' in out ? throwError(() => out) : of(out);
    }
    return this.http.post<RevokeResult>(`${this.base}/admin/principals/${principalId}/revoke`, body);
  }

  /**
   * GET /admin/oauth-grants — live (not revoked) grants, newest first.
   *
   * The grants of ANY principal. Both routes need P(`admin.users`). The self-service twins
   * under `/oauth/grants` reach the caller's own grants only, so a leaked agent token of
   * somebody else can be killed here and nowhere else.
   *
   * `principalId` narrows the list to one owner. The list drives its own status line,
   * so it opts out of the global loading overlay.
   */
  listOAuthGrants(query: OAuthGrantQuery = {}): Observable<Page<OAuthGrantAdmin>> {
    const limit = query.limit ?? 50;
    const offset = query.offset ?? 0;
    if (this.mock) {
      const words = (query.q ?? '').trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
      const all = this.store.oauthGrants.filter((g) => {
        if (query.principalId && g.principalId !== query.principalId) return false;
        const hay = [g.principalName, g.principalEmail, g.clientId, g.scope]
          .filter(Boolean)
          .join('\n')
          .toLocaleLowerCase();
        return words.every((w) => hay.includes(w));
      });
      return of({
        items: structuredCopy(all.slice(offset, offset + limit)),
        total: all.length,
        limit,
        offset,
      });
    }
    const params = withParams(
      new HttpParams().set('limit', String(limit)).set('offset', String(offset)),
      [
        ['principalId', query.principalId || null],
        ['q', query.q?.trim() || null],
      ],
    );
    return this.http.get<Page<OAuthGrantAdmin>>(`${this.base}/admin/oauth-grants`, {
      params,
      context: skipLoading(),
    });
  }

  /** DELETE /admin/oauth-grants/{id} — 204. A 404 means the grant is gone already. */
  revokeOAuthGrant(grantId: Uuid): Observable<void> {
    if (this.mock) {
      this.store.oauthGrants = this.store.oauthGrants.filter((g) => g.id !== grantId);
      return of(void 0);
    }
    return this.http.delete<void>(`${this.base}/admin/oauth-grants/${grantId}`);
  }

  /** Application types as an edit view (id + i18n name + gremium + budget flag). */
  listApplicationTypesFull(): Observable<ApplicationTypeFull[]> {
    if (this.mock) return of(structuredCopy([...byPosition(this.store.appTypes)]));
    return this.http
      .get<ApplicationTypeOutWire[]>(`${this.base}/admin/application-types`, {
        context: skipLoading(),
      })
      .pipe(map((list) => list.map(mapTypeFull)));
  }

  /** Move a type one place up (-1) or down (1) inside its group (spec 001183). */
  moveApplicationType(id: Uuid, by: -1 | 1): Observable<ApplicationTypeFull[]> {
    if (this.mock) {
      const row = this.store.appTypes.find((t) => t.id === id);
      const siblings = this.store.appTypes.filter((t) => (t.groupId ?? null) === (row?.groupId ?? null));
      const moved = new Map(swapPositions(siblings, id, by).map((t) => [t.id, t]));
      mockStore(this.store, { appTypes: this.store.appTypes.map((t) => moved.get(t.id) ?? t) });
      return of(structuredCopy([...byPosition(this.store.appTypes)]));
    }
    return this.http
      .post<ApplicationTypeOutWire[]>(`${this.base}/admin/application-types/${id}/move`, { by })
      .pipe(map((list) => list.map(mapTypeFull)));
  }

  /** The groups of Antragsarten in their order (spec 001180). */
  listApplicationTypeGroups(): Observable<ApplicationTypeGroupFull[]> {
    if (this.mock) return of(structuredCopy([...byPosition(this.store.appTypeGroups)]));
    return this.http
      .get<ApplicationTypeGroupOutWire[]>(`${this.base}/admin/application-type-groups`, {
        context: skipLoading(),
      })
      .pipe(map((list) => list.map(mapTypeGroup)));
  }

  /** Create a group at the end of the order. */
  createApplicationTypeGroup(body: ApplicationTypeGroupBody): Observable<ApplicationTypeGroupFull> {
    if (this.mock) {
      const created: ApplicationTypeGroupFull = {
        id: `atg-${this.store.appTypeGroups.length + 1}-${Date.now()}`,
        name: { ...body.name },
        text: { ...body.text },
        position: this.store.appTypeGroups.length,
      };
      mockStore(this.store, { appTypeGroups: [...this.store.appTypeGroups, created] });
      return of(structuredCopy(created));
    }
    return this.http
      .post<ApplicationTypeGroupOutWire>(`${this.base}/admin/application-type-groups`, {
        nameI18n: body.name,
        textI18n: body.text,
      })
      .pipe(map(mapTypeGroup));
  }

  /** Change the name and the text of a group. */
  updateApplicationTypeGroup(id: Uuid, body: ApplicationTypeGroupBody): Observable<ApplicationTypeGroupFull> {
    if (this.mock) {
      mockStore(this.store, {
        appTypeGroups: this.store.appTypeGroups.map((g) =>
          g.id === id ? { ...g, name: { ...body.name }, text: { ...body.text } } : g,
        ),
      });
      const row = this.store.appTypeGroups.find((g) => g.id === id);
      return row ? of(structuredCopy(row)) : throwError(() => ({ status: 404 }));
    }
    return this.http
      .patch<ApplicationTypeGroupOutWire>(`${this.base}/admin/application-type-groups/${id}`, {
        nameI18n: body.name,
        textI18n: body.text,
      })
      .pipe(map(mapTypeGroup));
  }

  /** Delete a group. Its types stay, without a group (spec 001180). */
  deleteApplicationTypeGroup(id: Uuid): Observable<void> {
    if (this.mock) {
      const start = this.store.appTypes.filter((t) => !t.groupId).length;
      const freed = this.store.appTypes.filter((t) => t.groupId === id).map((t) => t.id);
      mockStore(this.store, {
        appTypeGroups: this.store.appTypeGroups.filter((g) => g.id !== id),
        appTypes: this.store.appTypes.map((t) =>
          t.groupId === id ? { ...t, groupId: null, position: start + freed.indexOf(t.id) } : t,
        ),
      });
      return of(void 0);
    }
    return this.http
      .delete<unknown>(`${this.base}/admin/application-type-groups/${id}`)
      .pipe(map(() => void 0));
  }

  /** Move a group one place up (-1) or down (1) (spec 001183). */
  moveApplicationTypeGroup(id: Uuid, by: -1 | 1): Observable<ApplicationTypeGroupFull[]> {
    if (this.mock) {
      mockStore(this.store, { appTypeGroups: [...swapPositions(this.store.appTypeGroups, id, by)] });
      return of(structuredCopy(this.store.appTypeGroups));
    }
    return this.http
      .post<ApplicationTypeGroupOutWire[]>(`${this.base}/admin/application-type-groups/${id}/move`, {
        by,
      })
      .pipe(map((list) => list.map(mapTypeGroup)));
  }

  /** Create a new application type/form — POST /admin/application-types. */
  createApplicationType(body: ApplicationTypeCreateBody): Observable<ApplicationTypeFull> {
    if (this.mock) {
      const created: (typeof this.store.appTypes)[number] = {
        id: `f-${body.key || this.store.appTypes.length + 1}`,
        name: { ...body.name },
        gremiumId: body.gremiumId ?? null,
        hasBudget: body.hasBudget ?? false,
        activeFormVersionId: null,
        groupId: body.groupId ?? null,
        position: this.store.appTypes.filter((t) => (t.groupId ?? null) === (body.groupId ?? null)).length,
      };
      mockStore(this.store, { appTypes: [...this.store.appTypes, created] });
      return of(structuredCopy(created));
    }
    return this.http
      .post<ApplicationTypeOutWire>(`${this.base}/admin/application-types`, {
        key: body.key,
        nameI18n: body.name,
        gremiumId: body.gremiumId ?? null,
        hasBudget: body.hasBudget ?? false,
        groupId: body.groupId ?? null,
      })
      .pipe(map(mapTypeFull));
  }

  /** Edit application-type master data (title/gremium/budget) — PATCH. */
  updateApplicationType(id: Uuid, body: ApplicationTypeUpdateBody): Observable<void> {
    if (this.mock) {
      const row = this.store.appTypes.find((t) => t.id === id);
      if (row) {
        if (body.name) row.name = { ...body.name };
        if (body.gremiumId !== undefined) row.gremiumId = body.gremiumId;
        if (body.hasBudget !== undefined) row.hasBudget = body.hasBudget;
      }
      const audience = {
        ...(body.public !== undefined ? { public: body.public } : {}),
        ...(body.teamIds !== undefined ? { teamIds: [...body.teamIds] } : {}),
      };
      mockStore(this.store, {
        appTypes: this.store.appTypes.map((t) => (t.id === id ? { ...t, ...audience } : t)),
      });
      if (row && body.groupId !== undefined && body.groupId !== (row.groupId ?? null)) {
        const position = this.store.appTypes.filter((t) => (t.groupId ?? null) === body.groupId).length;
        mockStore(this.store, {
          appTypes: this.store.appTypes.map((t) => (t.id === id ? { ...t, groupId: body.groupId, position } : t)),
        });
      }
      return of(void 0);
    }
    const payload: Record<string, unknown> = {
      ...(body.name ? { nameI18n: body.name } : {}),
      ...(body.gremiumId !== undefined ? { gremiumId: body.gremiumId } : {}),
      ...(body.hasBudget !== undefined ? { hasBudget: body.hasBudget } : {}),
      ...(body.signatureRows !== undefined ? { signatureRows: body.signatureRows } : {}),
      ...(body.attachmentRequired !== undefined
        ? { attachmentRequired: body.attachmentRequired }
        : {}),
      ...(body.groupId !== undefined ? { groupId: body.groupId } : {}),
      ...(body.public !== undefined ? { public: body.public } : {}),
      ...(body.teamIds !== undefined ? { teamIds: body.teamIds } : {}),
    };
    return this.http
      .patch<unknown>(`${this.base}/admin/application-types/${id}`, payload)
      .pipe(map(() => void 0));
  }

  /** Delete an application type. It needs the dedicated permission `admin.types_delete`.
   *  The server answers 409 if applications of this type exist. */
  deleteApplicationType(id: Uuid): Observable<void> {
    if (this.mock) {
      this.store.appTypes = this.store.appTypes.filter((t) => t.id !== id);
      return of(void 0);
    }
    return this.http
      .delete<unknown>(`${this.base}/admin/application-types/${id}`)
      .pipe(map(() => void 0));
  }

  /** Load a type's current form version for editing. */
  getFormDraft(typeId: Uuid): Observable<FormDraft> {
    if (this.mock) {
      const draft = this.store.formDrafts[typeId];
      return of(draft ? structuredCopy(draft) : { applicationTypeId: typeId, fields: [] });
    }
    return this.http.get<FormDraft>(
      `${this.base}/admin/application-types/${typeId}/form-versions/latest`,
      { context: skipLoading() },
    );
  }

  /** POST a new form version. The server validates the definition against a JSON schema. */
  createFormVersion(
    typeId: Uuid,
    fields: FormFieldDef[],
    description?: I18nMap | null,
    rules: readonly FormRule[] = [],
  ): Observable<{ id: Uuid }> {
    if (this.mock) {
      const id = `formver-${fields.length}`;
      this.store.formDrafts[typeId] = {
        applicationTypeId: typeId,
        formVersionId: id,
        version: (this.store.formDrafts[typeId]?.version ?? 0) + 1,
        active: true,
        description: description ?? null,
        fields: mockTable(fields),
        rules: mockTable([...rules]),
      };
      const t = this.store.appTypes.find((x) => x.id === typeId);
      if (t) t.activeFormVersionId = id;
      return of({ id });
    }
    return this.http.post<{ id: Uuid }>(
      `${this.base}/admin/application-types/${typeId}/form-versions`,
      { fields, description: description ?? null, rules },
    );
  }

  /** Activate/deactivate a type's form — returns the updated draft. */
  setFormActive(typeId: Uuid, active: boolean): Observable<FormDraft> {
    if (this.mock) {
      const draft = this.store.formDrafts[typeId];
      if (draft) draft.active = active;
      const t = this.store.appTypes.find((x) => x.id === typeId);
      if (t) t.activeFormVersionId = active ? (draft?.formVersionId ?? null) : null;
      return of(draft ?? { applicationTypeId: typeId, active, fields: [] });
    }
    return this.http.patch<FormDraft>(
      `${this.base}/admin/application-types/${typeId}/form-active`,
      { active },
    );
  }

  /** Load the active global flow — `null` if none exists yet. */
  getGlobalFlow(): Observable<FlowGraph | null> {
    if (this.mock) return of(structuredCopy(this.store.flow));
    return this.http.get<FlowGraph | null>(`${this.base}/admin/flow-versions/global`);
  }

  /** Create the global flow as a new version. */
  createGlobalFlowVersion(graph: FlowGraph): Observable<{ id: Uuid }> {
    if (this.mock) {
      this.store.flow = mockTable(graph);
      return of({ id: `gflow-${graph.states.length}` });
    }
    return this.http.post<{ id: Uuid }>(`${this.base}/admin/flow-versions/global`, { graph });
  }

  listWebhooks(): Observable<WebhookConfig[]> {
    if (this.mock) return of(structuredCopy(this.store.webhooks));
    return this.http.get<WebhookConfig[]>(`${this.base}/admin/webhooks`);
  }

  saveWebhook(hook: WebhookConfig): Observable<WebhookConfig> {
    if (this.mock) return of(this.upsert(this.store.webhooks, hook, 'wh'));
    return hook.id
      ? this.http.patch<WebhookConfig>(`${this.base}/admin/webhooks/${hook.id}`, hook)
      : this.http.post<WebhookConfig>(`${this.base}/admin/webhooks`, hook);
  }

  /** The webhook event catalog with the fields of each event. Needs P(`webhook.manage`). */
  getWebhookCatalog(): Observable<WebhookCatalogEvent[]> {
    if (this.mock) return of(mockTable(MOCK_WEBHOOK_CATALOG));
    return this.http.get<WebhookCatalogEvent[]>(`${this.base}/admin/webhooks/catalog`);
  }

  /** Queue a test delivery with example values (spec 002416). */
  sendWebhookTest(id: Uuid): Observable<{ deliveryId: Uuid }> {
    if (this.mock) return of({ deliveryId: `test-${id}` });
    return this.http.post<{ deliveryId: Uuid }>(`${this.base}/admin/webhooks/${id}/test`, {});
  }

  /** Delete a webhook and its delivery history. Needs P(`webhook.manage`). */
  deleteWebhook(id: Uuid): Observable<void> {
    if (this.mock) {
      this.store.webhooks = this.store.webhooks.filter((h) => h.id !== id);
      return of(void 0);
    }
    return this.http.delete<void>(`${this.base}/admin/webhooks/${id}`);
  }

  /** Latest delivery state per webhook. Needs P(`webhook.manage`). The overlay stays
   *  off, because the call only decorates the list. */
  listWebhookDeliveryStatus(): Observable<WebhookDeliveryStatus[]> {
    if (this.mock) return of(mockTable(MOCK_WEBHOOK_STATUS));
    return this.http.get<WebhookDeliveryStatus[]>(
      `${this.base}/admin/webhooks/delivery-status`,
      { context: skipLoading() },
    );
  }

  /** `quiet` = the caller shows its own loading state (no overlay). */
  listGremiumRoles(gremiumId: Uuid, opts: { quiet?: boolean } = {}): Observable<GremiumRole[]> {
    if (this.mock) return of(structuredCopy(this.store.gremiumRoles.filter((r) => r.gremiumId === gremiumId)));
    return this.http
      .get<readonly RoleWire[]>(`${this.base}/roles`, {
        params: new HttpParams().set('teamId', gremiumId),
        context: opts.quiet ? skipLoading() : undefined,
      })
      .pipe(map((roles) => roles.map(roleRow)));
  }

  createGremiumRole(
    gremiumId: Uuid,
    body: { key: string; name: I18nMap; permissions?: string[] },
  ): Observable<GremiumRole> {
    if (this.mock) {
      const row = { id: `gr-${this.store.gremiumRoles.length + 1}`, gremiumId, ...body };
      this.store.gremiumRoles = [...this.store.gremiumRoles, row];
      return of(structuredCopy(row));
    }
    return this.http.post<RoleWire>(`${this.base}/teams/${gremiumId}/roles`, body).pipe(map(roleRow));
  }

  updateGremiumRole(
    id: Uuid,
    body: { name?: I18nMap; permissions?: string[] },
  ): Observable<GremiumRole> {
    if (this.mock) {
      const row = this.store.gremiumRoles.find((r) => r.id === id);
      if (row) Object.assign(row, body);
      return of(structuredCopy(row ?? { id, gremiumId: '', key: '', name: body.name ?? {} }));
    }
    return this.http.patch<RoleWire>(`${this.base}/roles/${id}`, body).pipe(map(roleRow));
  }

  /** Set a gremium role's granular permissions. */
  saveGremiumRolePermissions(id: Uuid, permissions: string[]): Observable<GremiumRole> {
    return this.updateGremiumRole(id, { permissions });
  }

  deleteGremiumRole(id: Uuid): Observable<void> {
    if (this.mock) {
      this.store.gremiumRoles = (this.store.gremiumRoles ?? []).filter((r) => r.id !== id);
      return of(void 0);
    }
    return this.http.delete<void>(`${this.base}/roles/${id}`);
  }

  /** Memberships of one gremium (read-only). The OIDC group sync writes them. */
  listGremiumMemberships(gremiumId: Uuid): Observable<GremiumMembership[]> {
    if (this.mock) {
      const byId = new Map(this.store.principals.map((p) => [p.id, p]));
      return of(
        structuredCopy(MOCK_GREMIUM_MEMBERSHIPS.filter((m) => m.gremiumId === gremiumId)).map((m) => ({
          ...m,
          displayName: byId.get(m.principalId)?.displayName ?? null,
          email: byId.get(m.principalId)?.email ?? null,
        })),
      );
    }
    return this.http.get<readonly TeamMemberWire[]>(`${this.base}/teams/${gremiumId}/members`).pipe(
      map((rows) =>
        rows.map((m) => ({
          id: `${m.roleId}:${m.principalId}`,
          principalId: m.principalId,
          gremiumId,
          gremiumRoleId: m.roleId,
          displayName: m.displayName,
          email: m.email,
          active: true,
        })),
      ),
    );
  }

  /**
   * Keyset-paged audit log. `before` is the cursor (id). Filter by action, actor or time.
   * Every audit-log endpoint needs P(audit.read).
   */
  listAuditLog(
    opts: {
      limit?: number;
      before?: number;
      action?: string;
      actor?: string;
      since?: string;
      until?: string;
      /** The search of the page (spec 002693): each word in the action, actor, target or data. */
      q?: string;
      /** The action keys whose shown label holds the search; they match as well. */
      labelActions?: readonly string[];
    } = {},
  ): Observable<AuditPage> {
    const limit = opts.limit ?? 50;
    if (this.mock) {
      const words = searchWords(opts.q ?? '');
      const items = this.store.audit.filter(
        (e) =>
          (!opts.action || e.action === opts.action) &&
          (!opts.actor || e.actor === opts.actor) &&
          (opts.before == null || e.id < opts.before) &&
          (!words.length ||
            (opts.labelActions ?? []).includes(e.action) ||
            textsMatch(words, [
              e.action,
              e.actor,
              e.actorName,
              e.targetType,
              e.targetId,
              JSON.stringify(e.data ?? {}),
            ])),
      );
      const page = items.slice(0, limit);
      const hasMore = items.length > limit;
      return of({
        items: structuredCopy(page),
        nextCursor: hasMore ? page[page.length - 1].id : null,
        hasMore,
      });
    }
    const params = withParams(new HttpParams().set('limit', String(limit)), [
      ['before', opts.before != null ? String(opts.before) : null],
      ['action', opts.action || null],
      ['actor', opts.actor || null],
      ['since', opts.since || null],
      ['until', opts.until || null],
      ['q', opts.q?.trim() || null],
    ]);
    const search = opts.q?.trim()
      ? (opts.labelActions ?? []).reduce((p, a) => p.append('labelAction', a), params)
      : params;
    return this.http.get<AuditPage>(`${this.base}/admin/audit`, {
      params: search,
      context: skipLoading(),
    });
  }

  /** Distinct audit-log actors (for the actor filter). */
  listAuditActors(): Observable<AuditActor[]> {
    if (this.mock) return of(mockTable(MOCK_AUDIT_ACTORS));
    return this.http.get<AuditActor[]>(`${this.base}/admin/audit/actors`);
  }

  /** Revert a config change from the audit log (P `audit.revert`).
   *  Status 409 = a newer state exists or the change is not revertible.
   *  Status 404 = the entry or the revision is missing. */
  revertAuditEntry(entryId: number): Observable<AuditRevertResult> {
    if (this.mock) {
      const entry = this.store.audit.find((e) => e.id === entryId);
      if (entry) entry.revertable = false;
      return of({
        revertedAuditId: entryId,
        entityType: entry?.targetType ?? '',
        entityId: entry?.targetId ?? '',
      });
    }
    return this.http.post<AuditRevertResult>(
      `${this.base}/admin/audit/${entryId}/revert`,
      {},
    );
  }

  /**
   * The newest stored check of the audit chain — GET /admin/audit/verify/latest
   * (P `audit.read`). `null` before the first check. A cheap read for the tiles.
   */
  latestAuditVerification(): Observable<AuditVerification | null> {
    if (this.mock) return of(structuredCopy(this.store.auditVerification));
    return this.http.get<AuditVerification | null>(`${this.base}/admin/audit/verify/latest`, {
      context: skipLoading(),
    });
  }

  /**
   * Check the whole chain now and store the result — POST /admin/audit/verify
   * (P `audit.verify`). 409 while another check runs, 429 inside the cooldown.
   */
  runAuditVerification(): Observable<AuditVerification> {
    if (this.mock) {
      const now = new Date().toISOString();
      const row: AuditVerification = {
        id: `av-${Date.now()}`,
        startedAt: now,
        finishedAt: now,
        valid: true,
        checked: this.store.audit.length,
        brokenAt: null,
        reason: null,
        trigger: 'manual',
        triggeredBy: null,
      };
      this.store.auditVerification = row;
      return of(structuredCopy(row));
    }
    return this.http.post<AuditVerification>(`${this.base}/admin/audit/verify`, {});
  }

  /**
   * Check the whole chain live, without a stored result — GET /admin/audit/verify
   * (P `audit.verify`). The tiles use it only while no stored check exists.
   */
  verifyAuditChain(): Observable<AuditChainCheck> {
    if (this.mock) {
      return of({ valid: true, checked: this.store.audit.length, brokenAt: null, reason: null });
    }
    return this.http.get<AuditChainCheck>(`${this.base}/admin/audit/verify`, {
      context: skipLoading(),
    });
  }

  /** Snapshots of a config entity (newest first) — version sidebar. */
  listConfigRevisions(
    entityType: string,
    entityId: string,
  ): Observable<ConfigRevision[]> {
    if (this.mock) {
      return of(
        structuredCopy(
          MOCK_SITE_REVISIONS.filter((r) => r.entityType === entityType && r.entityId === entityId),
        ),
      );
    }
    const params = new HttpParams()
      .set('entityType', entityType)
      .set('entityId', entityId);
    return this.http.get<ConfigRevision[]>(`${this.base}/admin/config-revisions`, {
      params,
      context: skipLoading(),
    });
  }

  /** Field diff of a snapshot against its predecessor (wire → array form). */
  getConfigRevisionDiff(id: Uuid): Observable<ConfigRevisionDiff> {
    if (this.mock) {
      const diff: ConfigRevisionDiff['diff'] =
        id === 'rev-12'
          ? {
              added: [],
              removed: [],
              changed: [
                { key: 'transitions[3].label', old: 'Zurückstellen', new: 'Nachforderung stellen' },
                { key: 'transitions[3].color', old: 'neutral', new: 'warning' },
              ],
            }
          : null;
      return of({
        id,
        entityType: id === 'rev-12' ? 'flow' : '',
        entityId: id === 'rev-12' ? 'global' : '',
        version: id === 'rev-12' ? 12 : 0,
        prevVersion: id === 'rev-12' ? 11 : null,
        diff,
      });
    }
    return this.http
      .get<ConfigRevisionDiffWire>(`${this.base}/admin/config-revisions/${id}/diff`, {
        context: skipLoading(),
      })
      .pipe(map((w) => ({ ...w, diff: mapDiff(w.diff) })));
  }

  /** Restore an earlier snapshot as the new active version (sidebar restore). */
  restoreConfigRevision(id: Uuid): Observable<void> {
    return this.http.post<void>(
      `${this.base}/admin/config-revisions/${id}/restore`,
      {},
    );
  }

  /** The notification config. Every notification-config endpoint needs P(admin.notifications). */
  getNotificationSettings(): Observable<NotificationSettings> {
    if (this.mock) {
      return of({ taskReminderEnabled: true, taskReminderAfterDays: 5, taskReminderRepeatDays: 7 });
    }
    return this.http.get<NotificationSettings>(`${this.base}/admin/notification-settings`, {
      context: skipLoading(),
    });
  }

  putNotificationSettings(
    settings: Partial<NotificationSettings>,
  ): Observable<NotificationSettings> {
    if (this.mock) {
      return of({
        taskReminderEnabled: true,
        taskReminderAfterDays: 5,
        taskReminderRepeatDays: 7,
        ...settings,
      });
    }
    return this.http.put<NotificationSettings>(
      `${this.base}/admin/notification-settings`,
      settings,
    );
  }

  /**
   * GET /admin/guest-settings — the confirm window and the link lifetime of guest
   * applications. The GET and the PUT need P(admin.deadlines).
   */
  getGuestSettings(): Observable<GuestSettings> {
    if (this.mock) return of(structuredCopy(this.store.guestSettings));
    return this.http.get<GuestSettings>(`${this.base}/admin/guest-settings`, {
      context: skipLoading(),
    });
  }

  /** PUT /admin/guest-settings — replaces both values; `linkTtlDays: null` = no expiry. */
  putGuestSettings(body: Pick<GuestSettings, 'confirmTtlHours' | 'linkTtlDays'>): Observable<GuestSettings> {
    if (this.mock) {
      this.store.guestSettings = { ...this.store.guestSettings, ...body };
      return of(structuredCopy(this.store.guestSettings));
    }
    return this.http.put<GuestSettings>(`${this.base}/admin/guest-settings`, body);
  }

  /**
   * GET /admin/meeting-settings — the earliest open and the end of the early window of
   * meetings. The GET and the PUT need P(admin.deadlines).
   */
  getMeetingSettings(): Observable<MeetingSettings> {
    if (this.mock) return of(structuredCopy(this.store.meetingSettings));
    return this.http.get<MeetingSettings>(`${this.base}/admin/meeting-settings`, {
      context: skipLoading(),
    });
  }

  /** PUT /admin/meeting-settings — replaces the value (minutes before the start). */
  putMeetingSettings(body: Pick<MeetingSettings, 'openLeadMinutes'>): Observable<MeetingSettings> {
    if (this.mock) {
      this.store.meetingSettings = { ...this.store.meetingSettings, ...body };
      return of(structuredCopy(this.store.meetingSettings));
    }
    return this.http.put<MeetingSettings>(`${this.base}/admin/meeting-settings`, body);
  }

  /** GET /admin/meeting-periods — the periods of the Geschäftsordnung (P admin.deadlines, (spec 000917)). */
  getMeetingPeriods(): Observable<MeetingPeriods> {
    if (this.mock) return of(structuredCopy(this.store.meetingPeriods));
    return this.http.get<MeetingPeriods>(`${this.base}/admin/meeting-periods`, { context: skipLoading() });
  }

  /** PUT /admin/meeting-periods — replaces every period. */
  putMeetingPeriods(body: MeetingPeriods): Observable<MeetingPeriods> {
    if (this.mock) return of({ ...body });
    return this.http.put<MeetingPeriods>(`${this.base}/admin/meeting-periods`, body);
  }

  /** GET /admin/meeting-defaults — the values that the form of a new Gremium starts with. */
  getGremiumDefaults(): Observable<GremiumDefaults> {
    if (this.mock) return of(structuredCopy(this.store.gremiumDefaults));
    return this.http.get<GremiumDefaults>(`${this.base}/admin/meeting-defaults`, {
      context: skipLoading(),
    });
  }

  /**
   * PUT /admin/meeting-defaults — replaces all values. No Gremium that exists changes.
   * The mock answers the body and stores nothing.
   */
  putGremiumDefaults(body: GremiumDefaults): Observable<GremiumDefaults> {
    if (this.mock) return of(structuredCopy(body));
    return this.http.put<GremiumDefaults>(`${this.base}/admin/meeting-defaults`, body);
  }

  private readonly mockStatuses = signal<Readonly<Record<StatusListKind, readonly StatusDef[]>>>({
    order: DEFAULT_STATUS_LISTS.order.map((status, i) => ({ ...status, used: i === 0 ? 3 : 1 })),
    event: DEFAULT_STATUS_LISTS.event.map((status) => ({ ...status, used: 0 })),
  });

  /** GET /admin/statuses/{kind} — a status list with the number of elements per status. */
  getStatusList(kind: StatusListKind): Observable<StatusList> {
    if (this.mock) return of({ kind, statuses: this.mockStatuses()[kind] });
    return this.http.get<StatusList>(`${this.base}/admin/statuses/${kind}`, { context: skipLoading() });
  }

  /**
   * PUT /admin/statuses/{kind} — replaces a list; each removed status in use names its
   * replacement (409 `status_in_use` without, 409 `status_in_flow` for a status the flow names).
   */
  putStatusList(kind: StatusListKind, body: StatusListBody): Observable<StatusList> {
    if (this.mock) {
      const used = new Map(this.mockStatuses()[kind].map((s) => [s.key, s.used ?? 0]));
      const moved = Object.entries(body.replacements);
      const statuses = body.statuses.map((s) => ({
        ...s,
        used: (used.get(s.key) ?? 0) + moved.filter(([, to]) => to === s.key).reduce((n, [from]) => n + (used.get(from) ?? 0), 0),
      }));
      this.mockStatuses.update((all) => ({ ...all, [kind]: statuses }));
      return of({ kind, statuses });
    }
    return this.http.put<StatusList>(`${this.base}/admin/statuses/${kind}`, body);
  }

  /**
   * GET /admin/login-settings — the session lifetimes of a browser tab and of the installed app.
   * The GET and the PUT need P(admin.users).
   */
  getLoginSettings(): Observable<LoginSettings> {
    if (this.mock) return of(structuredCopy(this.store.loginSettings));
    return this.http.get<LoginSettings>(`${this.base}/admin/login-settings`, {
      context: skipLoading(),
    });
  }

  /** PUT /admin/login-settings — replaces both lifetimes (whole days, 1 to 400). */
  putLoginSettings(body: Pick<LoginSettings, 'webSessionDays' | 'pwaSessionDays'>): Observable<LoginSettings> {
    if (this.mock) {
      this.store.loginSettings = {
        ...body,
        updatedAt: new Date().toISOString(),
        updatedBy: 'mock-admin',
      };
      return of(structuredCopy(this.store.loginSettings));
    }
    return this.http.put<LoginSettings>(`${this.base}/admin/login-settings`, body);
  }

  /**
   * GET /admin/help — the handbook link and the address of "Problem melden" ("Hilfe").
   * The GET and the PUT need P(admin.site).
   */
  getHelp(): Observable<HelpSettings> {
    if (this.mock) return of(structuredCopy(this.store.help));
    return this.http.get<HelpSettings>(`${this.base}/admin/help`, { context: skipLoading() });
  }

  /** PUT /admin/help — writes a new active site-config version. */
  putHelp(body: HelpSettings): Observable<HelpSettings> {
    if (this.mock) {
      this.store.help = { ...body };
      return of(structuredCopy(this.store.help));
    }
    return this.http.put<HelpSettings>(`${this.base}/admin/help`, body);
  }

  /** The list of the page Link-Hosts in the mock mode. */
  private readonly mockLinkHosts = signal<LinkHostsSettings>({ hosts: ['*.example.org', 'wiki.example.net'] });

  /** GET /admin/link-hosts — the hosts of web links (spec 003394, P(admin.integrations)). */
  getLinkHosts(): Observable<LinkHostsSettings> {
    if (this.mock) return of(structuredCopy(this.mockLinkHosts()));
    return this.http.get<LinkHostsSettings>(`${this.base}/admin/link-hosts`, { context: skipLoading() });
  }

  /** PUT /admin/link-hosts — writes a new active site-config version. */
  putLinkHosts(body: LinkHostsSettings): Observable<LinkHostsSettings> {
    if (this.mock) {
      this.mockLinkHosts.set({ hosts: [...new Set(body.hosts)] });
      return of(structuredCopy(this.mockLinkHosts()));
    }
    return this.http.put<LinkHostsSettings>(`${this.base}/admin/link-hosts`, body);
  }

  /** The Paperless connection of the mock mode. */
  private readonly mockPaperless = signal<PaperlessConnection>({ ...MOCK_PAPERLESS });

  /**
   * GET /admin/paperless — the Paperless connection and the switch of the insert, without
   * the token. Every route of the page needs P(admin.integrations).
   */
  getPaperless(): Observable<PaperlessConnection> {
    if (this.mock) return of(this.mockPaperless());
    return this.http.get<PaperlessConnection>(`${this.base}/admin/paperless`, {
      context: skipLoading(),
    });
  }

  /** PUT /admin/paperless — 422 `paperless_host_not_allowed` for a host the deploy does not allow. */
  putPaperless(body: PaperlessConnectionIn): Observable<PaperlessConnection> {
    if (this.mock) {
      const { token, ...rest } = body;
      this.mockPaperless.update((stored) => ({ ...stored, ...rest, tokenSet: stored.tokenSet || !!token }));
      return of(this.mockPaperless());
    }
    return this.http.put<PaperlessConnection>(`${this.base}/admin/paperless`, body);
  }

  /** POST /admin/paperless/test — calls Paperless with the stored connection. */
  testPaperless(): Observable<PaperlessTestResult> {
    if (this.mock) return of({ ok: true, error: null });
    return this.http.post<PaperlessTestResult>(`${this.base}/admin/paperless/test`, {});
  }

  /**
   * GET /admin/paperless/tags — the tags of Paperless for the fields of the import
   * (spec 003461); 503 `paperless_unavailable` while Paperless does not answer.
   */
  getPaperlessTags(): Observable<readonly PaperlessTag[]> {
    if (this.mock) return of(MOCK_PAPERLESS_TAGS);
    return this.http.get<readonly PaperlessTag[]>(`${this.base}/admin/paperless/tags`, {
      context: skipLoading(),
    });
  }

  /** GET /admin/paperless/import — the last run of the import and its refusals (spec 003473). */
  getPaperlessImport(): Observable<PaperlessImportState> {
    if (this.mock) return of(MOCK_PAPERLESS_IMPORT);
    return this.http.get<PaperlessImportState>(`${this.base}/admin/paperless/import`, {
      context: skipLoading(),
    });
  }

  /** The feature switches of the mock mode. */
  private readonly mockFeatures = signal<FeatureSwitches>({ ...MOCK_FEATURES });

  /**
   * GET /admin/features — the stored switch of each feature ("Funktionen"). The GET and
   * the PUT need P(admin.features).
   */
  getFeatures(): Observable<FeatureSwitches> {
    if (this.mock) return of(this.mockFeatures());
    return this.http.get<FeatureSwitches>(`${this.base}/admin/features`, {
      context: skipLoading(),
    });
  }

  /**
   * PUT /admin/features — writes a new active site-config version. 409 `feature_in_use`
   * while the Antrag flow or an Antragsart uses a feature that would go off.
   */
  putFeatures(body: FeatureSwitches): Observable<FeatureSwitches> {
    if (this.mock) {
      this.mockFeatures.set({ ...body });
      return of(this.mockFeatures());
    }
    return this.http.put<FeatureSwitches>(`${this.base}/admin/features`, body);
  }

  /**
   * The DSGVO erasure requests. `quiet` = the caller shows its own loading state (no
   * overlay). Every DSGVO/privacy endpoint needs P(privacy.erase).
   */
  listErasures(
    status?: ErasureStatus,
    opts: { quiet?: boolean } = {},
  ): Observable<ErasureRequest[]> {
    if (this.mock) {
      const rows = status
        ? this.store.erasures.filter((r) => r.status === status)
        : this.store.erasures;
      return of(structuredCopy(rows));
    }
    const params = withParams(new HttpParams(), [['status', status || null]]);
    return this.http.get<ErasureRequest[]>(`${this.base}/admin/privacy/erasures`, {
      params,
      context: opts.quiet ? skipLoading() : undefined,
    });
  }

  executeErasure(id: Uuid): Observable<ErasureRequest> {
    if (this.mock) {
      const row = this.store.erasures.find((r) => r.id === id);
      if (row) row.status = 'executed';
      return of(structuredCopy(row ?? ({ id } as ErasureRequest)));
    }
    return this.http.post<ErasureRequest>(
      `${this.base}/admin/privacy/erasures/${id}/execute`,
      {},
    );
  }

  rejectErasure(id: Uuid, reason?: string | null): Observable<ErasureRequest> {
    if (this.mock) {
      const row = this.store.erasures.find((r) => r.id === id);
      if (row) {
        row.status = 'rejected';
        row.reason = reason ?? null;
      }
      return of(structuredCopy(row ?? ({ id } as ErasureRequest)));
    }
    return this.http.post<ErasureRequest>(
      `${this.base}/admin/privacy/erasures/${id}/reject`,
      { reason: reason ?? null },
    );
  }

  /** Erase an account. */
  erasePrincipal(id: Uuid): Observable<PrincipalErasure> {
    if (this.mock) return of({});
    return this.http.post<PrincipalErasure>(
      `${this.base}/admin/privacy/principals/${id}/erase`,
      {},
    );
  }

  getPrivacySettings(): Observable<PrivacySettings> {
    if (this.mock) return of(structuredCopy(this.store.privacySettings));
    return this.http.get<PrivacySettings>(`${this.base}/admin/privacy/settings`);
  }

  putPrivacySettings(settings: PrivacySettings): Observable<PrivacySettings> {
    if (this.mock) {
      this.store.privacySettings = structuredCopy(settings);
      return of(structuredCopy(this.store.privacySettings));
    }
    return this.http.put<PrivacySettings>(`${this.base}/admin/privacy/settings`, settings);
  }

  /**
   * GET /admin/backups — the catalogue plus what this installation can do.
   * `quiet` = the caller shows its own loading state (no overlay).
   *
   * The backup calls need P backup.manage. The archive itself never passes through the
   * browser except as a signed download; these calls move metadata only.
   */
  listBackups(opts: { quiet?: boolean } = {}): Observable<BackupList> {
    if (this.mock) {
      return of({
        items: structuredCopy(this.store.backups),
        enabled: true,
        restoreEnabled: true,
        retentionCount: 14,
      });
    }
    return this.http.get<BackupList>(`${this.base}/admin/backups`, {
      context: opts.quiet ? skipLoading() : undefined,
    });
  }

  /**
   * GET /admin/backups/{id} — one row. The page polls this while a job runs.
   *
   * The poll runs on a timer, so it must not raise the global loading overlay.
   */
  getBackup(id: Uuid): Observable<Backup> {
    if (this.mock) {
      const row = this.store.backups.find((b) => b.id === id);
      return of(structuredCopy(row ?? ({ id } as Backup)));
    }
    return this.http.get<Backup>(`${this.base}/admin/backups/${id}`, {
      context: skipLoading(),
    });
  }

  /**
   * POST /admin/backups — 202 with the whole pending row. The worker builds the archive.
   *
   * The mock answers `pending` like the API and stores the finished row, so the next poll
   * finishes the row and the mock shows the same row the page shows against the real API.
   */
  createBackup(note?: string | null): Observable<Backup> {
    if (this.mock) {
      const row: Backup = {
        id: `b-${this.store.backups.length + 1}`,
        kind: 'manual',
        status: 'pending',
        createdAt: new Date().toISOString(),
        finishedAt: null,
        sizeBytes: null,
        objectCount: null,
        note: note ?? null,
        pinned: false,
      };
      this.addMockBackup({
        ...row,
        status: 'done',
        finishedAt: row.createdAt,
        sizeBytes: 12_582_912,
        objectCount: 8,
      });
      return of(structuredCopy(row));
    }
    return this.http.post<Backup>(`${this.base}/admin/backups`, { note: note ?? null });
  }

  /** Put a new row at the top of the mock catalogue, the place of the newest backup. */
  private addMockBackup(row: Backup): void {
    this.store.backups.unshift(row);
  }

  /** PATCH /admin/backups/{id} — edit the note, or pin against retention. */
  updateBackup(id: Uuid, patch: { note?: string | null; pinned?: boolean }): Observable<Backup> {
    if (this.mock) {
      const row = this.store.backups.find((b) => b.id === id);
      if (row) Object.assign(row, patch);
      return of(structuredCopy(row ?? ({ id } as Backup)));
    }
    return this.http.patch<Backup>(`${this.base}/admin/backups/${id}`, patch);
  }

  /**
   * GET /admin/backups/{id}/export — the archive bytes.
   *
   * A blob, NOT a URL: MinIO sits on the internal Docker network, so a presigned S3
   * URL binds a host the browser cannot resolve. The API streams the object instead.
   */
  exportBackup(id: Uuid): Observable<Blob> {
    if (this.mock) return of(new Blob([], { type: 'application/octet-stream' }));
    return this.http.get(`${this.base}/admin/backups/${id}/export`, {
      responseType: 'blob',
    });
  }

  /** POST /admin/backups/import — take an uploaded archive into the catalogue. */
  importBackup(file: File): Observable<Backup> {
    if (this.mock) {
      const now = new Date().toISOString();
      const row: Backup = {
        id: `b-${this.store.backups.length + 1}`,
        kind: 'imported',
        status: 'done',
        createdAt: now,
        finishedAt: now,
        sizeBytes: file.size,
        objectCount: 8,
        note: null,
        pinned: false,
      };
      this.addMockBackup(row);
      return of(structuredCopy(row));
    }
    const body = new FormData();
    body.append('file', file);
    return this.http.post<Backup>(`${this.base}/admin/backups/import`, body);
  }

  /**
   * POST /admin/backups/{id}/restore — 202. DESTRUCTIVE.
   *
   * The worker takes a `pre_restore` safety archive first, then replaces the database
   * and the attachment bucket. Everybody is logged out, the caller included, because
   * the session table comes from the archive too.
   */
  restoreBackup(id: Uuid): Observable<Backup> {
    if (this.mock) {
      const row = this.store.backups.find((b) => b.id === id);
      return of(structuredCopy(row ?? ({ id } as Backup)));
    }
    return this.http.post<Backup>(`${this.base}/admin/backups/${id}/restore`, {
      confirm: BACKUP_RESTORE_CONFIRMATION,
    });
  }

  /** DELETE /admin/backups/{id} — refused while the archive is pinned. */
  deleteBackup(id: Uuid): Observable<void> {
    if (this.mock) {
      this.store.backups = this.store.backups.filter((b) => b.id !== id);
      return of(void 0);
    }
    return this.http.delete<void>(`${this.base}/admin/backups/${id}`);
  }

  /** DSGVO data export (Art. 15) as an XLSX blob (by email). */
  downloadAuskunft(email: string): Observable<Blob> {
    if (this.mock) return of(new Blob([], { type: 'application/octet-stream' }));
    const params = new HttpParams().set('email', email);
    return this.http.get(`${this.base}/admin/privacy/export`, {
      params,
      responseType: 'blob',
    });
  }

  /** The mock PDF branding: the mock keeps no file, only its data. */
  private readonly mockPdfAssets = signal<Readonly<Record<PdfSlot, PdfAsset | null>>>({
    logo: null,
    footer: null,
  });

  private setMockPdfAsset(slot: PdfSlot, asset: PdfAsset | null): void {
    this.mockPdfAssets.update((all) => ({ ...all, [slot]: asset }));
  }

  /** GET /admin/pdf-assets/{slot} — the graphic of the slot, or `null` (spec 000891, 000892). */
  getPdfAsset(slot: PdfSlot): Observable<PdfAsset | null> {
    if (this.mock) return of(this.mockPdfAssets()[slot]);
    return this.http.get<PdfAsset | null>(`${this.base}/admin/pdf-assets/${slot}`);
  }

  /** PUT /admin/pdf-assets/{slot} — multipart upload that replaces the graphic. */
  uploadPdfAsset(slot: PdfSlot, file: File): Observable<PdfAsset> {
    if (this.mock) {
      const asset = { fileName: file.name, mime: file.type, size: file.size };
      this.setMockPdfAsset(slot, asset);
      return of(asset);
    }
    const form = new FormData();
    form.append('file', file);
    return this.http.put<PdfAsset>(`${this.base}/admin/pdf-assets/${slot}`, form);
  }

  /** DELETE /admin/pdf-assets/{slot} — the PDFs then carry no graphic there. */
  deletePdfAsset(slot: PdfSlot): Observable<void> {
    if (this.mock) {
      this.setMockPdfAsset(slot, null);
      return of(undefined);
    }
    return this.http.delete<void>(`${this.base}/admin/pdf-assets/${slot}`);
  }

  getSiteConfig(): Observable<SiteConfig> {
    if (this.mock) return of(structuredCopy(this.store.site));
    return this.http.get<SiteConfig>(`${this.base}/admin/site-config`);
  }

  /** Save the branding as the new active version — PUT /admin/site-config. */
  saveSiteConfig(branding: Branding): Observable<SiteConfig> {
    if (this.mock) {
      this.store.site.branding = mockTable(branding);
      this.store.site.version += 1;
      return of(structuredCopy(this.store.site));
    }
    return this.http.put<SiteConfig>(`${this.base}/admin/site-config`, branding);
  }

  private upsert<T extends { id: Uuid }>(list: T[], item: T, prefix: string): T {
    if (item.id) {
      const idx = list.findIndex((x) => x.id === item.id);
      if (idx >= 0) list[idx] = structuredCopy(item);
      return structuredCopy(item);
    }
    const created = { ...structuredCopy(item), id: `${prefix}-${list.length + 1}` };
    list.push(created);
    return structuredCopy(created);
  }
}

/** `params` with each pair set whose value is not null, in order. */
function withParams(
  params: HttpParams,
  pairs: readonly (readonly [string, string | null])[],
): HttpParams {
  return pairs.reduce((acc, [key, value]) => (value === null ? acc : acc.set(key, value)), params);
}

/** Deep copy without assuming `structuredClone` is available (jsdom-safe). */
let mockSeq = 0;

/** Mock store: add a row with a fresh id. */
function mockInsert<T extends { readonly id: Uuid }>(
  rows: T[],
  prefix: string,
  body: Omit<T, 'id'>,
): Observable<T> {
  const row = { ...body, id: `${prefix}-new-${++mockSeq}` } as T;
  rows.push(row);
  return of(structuredCopy(row));
}

/** Mock store: change one row. An unknown id answers 404 like the backend. */
function mockPatch<T extends { readonly id: Uuid }>(
  rows: T[],
  id: Uuid,
  patch: Partial<NoInfer<T>>,
): Observable<T> {
  const row = rows.find((r) => r.id === id);
  if (!row) return throwError(() => ({ status: 404 }));
  Object.assign(row, patch);
  return of(structuredCopy(row));
}

/** Mock store: remove one row. An unknown id is a no-op. */
function mockRemove<T extends { readonly id: Uuid }>(rows: T[], id: Uuid): Observable<void> {
  const i = rows.findIndex((r) => r.id === id);
  if (i >= 0) rows.splice(i, 1);
  return of(void 0);
}

/** Types a value as a mock-store row. It copies nothing. */
function mockRow<T>(value: T): MockRow<T> {
  return value as MockRow<T>;
}

/** A deep copy of `value` for the mock store, whose rows can change. */
function mockTable<T>(value: T): MockRow<T> {
  return mockRow(structuredCopy(value));
}

function structuredCopy<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

/**
 * Agent-token stubs for mock mode, with the real scope keys. The second row has no owner
 * name, so the placeholder is visible without a backend.
 */
const MOCK_OAUTH_GRANTS: readonly OAuthGrantAdmin[] = [
  {
    id: 'grant-1',
    principalId: 'p-1',
    principalName: 'Alex Admin',
    principalEmail: 'alex@stupa.example',
    clientId: 'antragsplattform-mcp',
    scope: 'read meetings:write votes:write',
    createdAt: '2026-06-01T10:00:00+00:00',
    accessExpiresAt: '2026-06-02T10:00:00+00:00',
    refreshExpiresAt: '2026-07-01T10:00:00+00:00',
  },
  {
    id: 'grant-2',
    principalId: 'p-2',
    principalName: null,
    principalEmail: null,
    clientId: 'antragsplattform-mcp',
    scope: 'read',
    createdAt: '2026-05-02T08:30:00+00:00',
    accessExpiresAt: '2026-05-02T16:30:00+00:00',
    refreshExpiresAt: '2026-06-01T08:30:00+00:00',
  },
  {
    id: 'grant-3',
    principalId: 'p-4',
    principalName: 'Kim Kasse',
    principalEmail: 'kim@stupa.example',
    clientId: 'antragsplattform-mcp',
    scope: 'read applications:write budget:write forms:write flows:write',
    createdAt: '2026-04-20T13:31:00+00:00',
    accessExpiresAt: '2026-05-20T13:31:00+00:00',
    refreshExpiresAt: '2026-07-19T13:31:00+00:00',
  },
];

/** CD-variant stubs for mock mode — the real list comes from the backend. */
const MOCK_CD_VARIANT_OPTIONS: readonly CdVariantOption[] = [
  { id: 'cd-stupa', key: 'stupa', name: 'STUPA' },
  { id: 'cd-asta', key: 'asta', name: 'AStA' },
];

/** Application-type stubs for mock mode — real types come from the backend. */
const MOCK_APP_TYPE_OPTIONS: readonly ApplicationTypeOption[] = [
  { id: '11111111-1111-1111-1111-111111111111', name: 'Finanzantrag' },
  { id: '22222222-2222-2222-2222-222222222222', name: 'Sonstiger Antrag' },
];

/** Minimal schema stub for mock mode (real schemas come from the backend). */
const MOCK_CONFIG_SCHEMAS: ConfigSchemas = {
  FormFieldDef: { title: 'FormFieldDef', type: 'object' },
  FlowGraph: { title: 'FlowGraph', type: 'object' },
};
