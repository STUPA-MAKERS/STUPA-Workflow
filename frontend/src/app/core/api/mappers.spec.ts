import {
  mapApplication,
  mapApplicationCreated,
  mapApplicationListItem,
  mapApplicationType,
  mapAttachment,
  mapBulkOption,
  mapComment,
  mapMeeting,
  mapMeetingPage,
  mapMeetingVote,
  mapProtocol,
  mapSignedUrl,
  mapState,
  mapTimelineEvent,
  mapTransition,
  mapVersion,
  messageFiles,
  toApplicationCreateBody,
} from './mappers';
import type {
  ApplicationOutWire,
  ApplicationListItemWire,
  ApplicationTypeListItemWire,
  AttachmentOutWire,
  CommentOutWire,
  MeetingOutWire,
  MeetingPageWire,
  MeetingVoteOutWire,
  NewApplication,
  ProtocolOutWire,
  StateOutWire,
  TimelineEventOutWire,
  TransitionOutWire,
  VersionOutWire,
} from './models';

const STATE: StateOutWire = {
  id: 's1',
  key: 'submitted',
  label: { de: 'Eingereicht', en: 'Submitted' },
  color: '#4a90d9',
  editAllowed: true,
};

describe('mapState', () => {
  it('resolves the i18n label for the requested language', () => {
    expect(mapState(STATE, 'en')?.label).toBe('Submitted');
    expect(mapState(STATE, 'de')?.label).toBe('Eingereicht');
  });

  it('falls back to en, then de, for an extra language', () => {
    expect(mapState(STATE, 'fr')?.label).toBe('Submitted');
    expect(mapState({ ...STATE, label: { de: 'Eingereicht' } }, 'fr')?.label).toBe('Eingereicht');
  });

  it('keeps the structural fields (id/key/color/editAllowed)', () => {
    expect(mapState(STATE, 'de')).toEqual({
      id: 's1',
      key: 'submitted',
      label: 'Eingereicht',
      color: '#4a90d9',
      editAllowed: true,
      kind: 'normal',
      isApproved: false,
    });
  });

  it('returns null for null/undefined input', () => {
    expect(mapState(null, 'de')).toBeNull();
    expect(mapState(undefined, 'de')).toBeNull();
  });
});

describe('mapApplication', () => {
  const wire: ApplicationOutWire = {
    id: 'a1',
    typeId: 't1',
    state: STATE,
    gremiumId: 'g1',
    budgetId: 'c1',
    fiscalYearId: 'fy1',
    amount: '250.00',
    currency: 'EUR',
    data: { title: 'Fest' },
    version: 3,
    lang: 'de',
    createdAt: '2026-06-05T10:00:00Z',
    updatedAt: '2026-06-06T10:00:00Z',
    applicant: { email: 'a@b.de', name: 'Max', anonymized: false },
  };

  /** A field that is absent on the wire means not archived, not "unknown". */
  it('maps every camelCase field into the view model 1:1', () => {
    const view = mapApplication(wire, 'de');
    expect(view).toEqual({
      id: 'a1',
      typeId: 't1',
      typeName: '',
      state: { id: 's1', key: 'submitted', label: 'Eingereicht', color: '#4a90d9', editAllowed: true, kind: 'normal', isApproved: false },
      gremiumId: 'g1',
      budgetId: 'c1',
      fiscalYearId: 'fy1',
      amount: '250.00',
      currency: 'EUR',
      data: { title: 'Fest' },
      version: 3,
      lang: 'de',
      createdAt: '2026-06-05T10:00:00Z',
      updatedAt: '2026-06-06T10:00:00Z',
      applicant: { email: 'a@b.de', name: 'Max', anonymized: false },
      canEdit: false,
      canEditLocked: false,
      isOwner: false,
      archivedAt: null,
      stateSince: null,
      hiddenKeys: [],
      capture: null,
      approvedAmount: null,
      decision: null,
      observer: false,
      submittedBy: null,
    });
  });

  it('passes the observer flag and the applicant name of an observer through', () => {
    const view = mapApplication({ ...wire, observer: true, submittedBy: 'Luis Meyer' }, 'de');
    expect(view.observer).toBe(true);
    expect(view.submittedBy).toBe('Luis Meyer');
  });

  it('passes the decision and the approved amount through', () => {
    const decision = {
      requestedAmount: '250.00',
      approvedAmount: '200.00',
      amountDeviates: true,
      conditions: ['Belege'],
      decidedAt: '2026-09-29T19:41:00Z',
      voteId: null,
      gremiumName: 'StuPa',
      meetingTitle: null,
      agendaPosition: null,
    };
    const view = mapApplication({ ...wire, approvedAmount: '200.00', decision }, 'de');
    expect(view.approvedAmount).toBe('200.00');
    expect(view.decision).toEqual(decision);
  });

  it('passes the capture block through', () => {
    const capture = {
      capturedBy: { kind: 'gremium' as const, displayName: 'StuPa' },
      capturedAt: '2026-10-05T10:00:00Z',
      receivedOn: '2026-10-01',
      intake: 'per PDF',
    };
    expect(mapApplication({ ...wire, capture }, 'de').capture).toEqual(capture);
  });

  it('passes hiddenKeys through', () => {
    const view = mapApplication({ ...wire, hiddenKeys: ['iban'] }, 'de');
    expect(view.hiddenKeys).toEqual(['iban']);
  });

  it('passes stateSince through', () => {
    const view = mapApplication({ ...wire, stateSince: '2026-09-28T14:30:00Z' }, 'de');
    expect(view.stateSince).toBe('2026-09-28T14:30:00Z');
  });

  it('normalises omitted optionals to null and missing data to {}', () => {
    const minimal: ApplicationOutWire = {
      id: 'a2',
      typeId: 't2',
      data: { x: 1 },
      version: 1,
      createdAt: '2026-06-05T10:00:00Z',
      updatedAt: '2026-06-05T10:00:00Z',
    };
    const view = mapApplication(minimal, 'de');
    expect(view.state).toBeNull();
    expect(view.gremiumId).toBeNull();
    expect(view.amount).toBeNull();
    expect(view.currency).toBeNull();
    expect(view.lang).toBeNull();
    expect(view.applicant).toBeNull();
    expect(view.data).toEqual({ x: 1 });
  });
});

describe('mapApplicationListItem', () => {
  it('maps the list item and resolves the state label', () => {
    const wire: ApplicationListItemWire = {
      id: 'a1',
      typeId: 't1',
      state: STATE,
      amount: '10.00',
      currency: 'EUR',
      createdAt: '2026-06-05T10:00:00Z',
      updatedAt: '2026-06-05T10:00:00Z',
    };
    const view = mapApplicationListItem(wire, 'en');
    expect(view.state?.label).toBe('Submitted');
    expect(view.gremiumId).toBeNull();
    expect(view.amount).toBe('10.00');
    expect(view.stateSince).toBeNull();
  });

  it('passes stateSince through', () => {
    const view = mapApplicationListItem(
      {
        id: 'a1',
        typeId: 't1',
        createdAt: '2026-06-05T10:00:00Z',
        updatedAt: '2026-06-05T10:00:00Z',
        stateSince: '2026-09-28T14:30:00Z',
      },
      'de',
    );
    expect(view.stateSince).toBe('2026-09-28T14:30:00Z');
  });
});

describe('mapTimelineEvent', () => {
  it('derives the label from the resolved toState', () => {
    const wire: TimelineEventOutWire = {
      fromStateId: null,
      toStateId: 's1',
      toState: STATE,
      actor: 'Referat',
      at: '2026-06-05T10:00:00Z',
      note: 'ok',
    };
    const view = mapTimelineEvent(wire, 'en');
    expect(view).toEqual({
      toStateId: 's1',
      toState: { id: 's1', key: 'submitted', label: 'Submitted', color: '#4a90d9', editAllowed: true, kind: 'normal', isApproved: false },
      label: 'Submitted',
      transitionLabel: null,
      actor: 'Referat',
      actorInfo: null,
      at: '2026-06-05T10:00:00Z',
      note: 'ok',
      voteId: null,
      voteDeleted: false,
      decision: null,
      kind: 'status',
      forced: false,
      forceReason: null,
      outsideDecision: null,
      amountChange: null,
      order: null,
      budgetSkipped: null,
    });
  });

  it('carries the cause of a cost-centre action that assigned nothing', () => {
    const skip = { action: 'assignBudget', reason: 'not_in_year', year: '2027' };
    const wire: TimelineEventOutWire = {
      toStateId: 's1',
      at: '2026-06-05T10:00:00Z',
      kind: 'budgetSkipped',
      budgetSkipped: skip,
    };
    expect(mapTimelineEvent(wire, 'de')).toMatchObject({ kind: 'budgetSkipped', budgetSkipped: skip });
  });

  it('carries the vote of a branch event and the deleted flag', () => {
    const base: TimelineEventOutWire = { toStateId: 's1', at: '2026-06-05T10:00:00Z', note: 'vote:passed' };
    expect(mapTimelineEvent({ ...base, voteId: 'v1' }, 'de')).toMatchObject({ voteId: 'v1', voteDeleted: false });
    expect(mapTimelineEvent({ ...base, voteDeleted: true }, 'de')).toMatchObject({
      voteId: null,
      voteDeleted: true,
    });
  });

  it('passes the resolved actor through', () => {
    const wire: TimelineEventOutWire = {
      toStateId: 's1',
      actor: 'system:deadlines',
      actorInfo: { kind: 'system', key: 'deadlines' },
      at: '2026-06-05T10:00:00Z',
    };
    expect(mapTimelineEvent(wire, 'de').actorInfo).toEqual({ kind: 'system', key: 'deadlines' });
  });

  it('resolves the transition label to the locale', () => {
    const wire: TimelineEventOutWire = {
      toStateId: 's1',
      toState: STATE,
      transitionLabel: { de: 'Genehmigen', en: 'Approve' },
      at: '2026-06-05T10:00:00Z',
    };
    expect(mapTimelineEvent(wire, 'en').transitionLabel).toBe('Approve');
    expect(mapTimelineEvent(wire, 'de').transitionLabel).toBe('Genehmigen');
  });

  it('falls back to an empty label and null defaults when toState is absent', () => {
    const wire: TimelineEventOutWire = { toStateId: 's9', at: '2026-06-05T10:00:00Z' };
    const view = mapTimelineEvent(wire, 'de');
    expect(view.label).toBe('');
    expect(view.toState).toBeNull();
    expect(view.actor).toBeNull();
    expect(view.note).toBeNull();
  });
});

describe('mapComment', () => {
  it('derives isPublic=true from visibility "public"', () => {
    const wire: CommentOutWire = {
      id: 'c1',
      author: 'Referat',
      authorKind: 'principal',
      body: 'Hallo',
      visibility: 'public',
      at: '2026-06-05T13:00:00Z',
    };
    expect(mapComment(wire)).toEqual({
      id: 'c1',
      author: 'Referat',
      authorKind: 'principal',
      authorInfo: null,
      body: 'Hallo',
      visibility: 'public',
      isPublic: true,
      isOwn: false,
      at: '2026-06-05T13:00:00Z',
      editedAt: null,
      attachments: [],
      mentions: [],
    });
  });

  it('maps the files of a comment', () => {
    const files = [{ id: 'f', filename: 'a.pdf', mime: 'application/pdf', size: 1, scanState: 'clean' as const }];
    const wire: CommentOutWire = {
      id: 'c5',
      authorKind: 'principal',
      body: '',
      visibility: 'public',
      at: '2026-06-05T13:00:00Z',
      attachments: files,
    };
    expect(mapComment(wire).attachments).toEqual(files);
  });

  it('maps the time of the last edit', () => {
    const wire: CommentOutWire = {
      id: 'c4',
      authorKind: 'principal',
      body: 'geändert',
      visibility: 'internal',
      at: '2026-06-05T13:00:00Z',
      editedAt: '2026-06-05T13:20:00Z',
    };
    expect(mapComment(wire).editedAt).toBe('2026-06-05T13:20:00Z');
  });

  it('maps isOwn from the wire (default false when absent)', () => {
    const wire: CommentOutWire = {
      id: 'c3',
      authorKind: 'principal',
      body: 'meins',
      visibility: 'public',
      at: '2026-06-05T13:00:00Z',
      isOwn: true,
    };
    expect(mapComment(wire).isOwn).toBe(true);
  });

  it('derives isPublic=false for an internal comment and null author', () => {
    const wire: CommentOutWire = {
      id: 'c2',
      authorKind: 'applicant',
      body: 'intern',
      visibility: 'internal',
      at: '2026-06-05T13:00:00Z',
    };
    const view = mapComment(wire);
    expect(view.isPublic).toBe(false);
    expect(view.author).toBeNull();
  });
});

describe('mapApplicationType', () => {
  it('maps public fields and defaults admin-only fields to null', () => {
    const wire: ApplicationTypeListItemWire = {
      id: 't1',
      name: 'Finanzantrag',
      hasBudget: true,
      active: true,
      activeFormVersionId: 'v1',
    };
    expect(mapApplicationType(wire)).toEqual({
      id: 't1',
      name: 'Finanzantrag',
      active: true,
      hasBudget: true,
      activeFormVersionId: 'v1',
      key: null,
      gremiumId: null,
      groupId: null,
      usable: true,
    });
  });

  it('passes admin fields through when present', () => {
    const wire: ApplicationTypeListItemWire = {
      id: 't1',
      name: 'Finanzantrag',
      hasBudget: false,
      active: false,
      key: 'fin',
      gremiumId: 'g1',
    };
    const view = mapApplicationType(wire);
    expect(view.key).toBe('fin');
    expect(view.gremiumId).toBe('g1');
    expect(view.activeFormVersionId).toBeNull();
  });
});

describe('mapTransition', () => {
  it('resolves the i18n label and keeps the state ids', () => {
    const wire: TransitionOutWire = {
      id: 'tr1',
      fromStateId: 's1',
      toStateId: 's2',
      label: { de: 'Annehmen', en: 'Accept' },
    };
    expect(mapTransition(wire, 'en')).toEqual({
      id: 'tr1',
      fromStateId: 's1',
      toStateId: 's2',
      label: 'Accept',
      color: null,
      addsToAgenda: false,
      agendaGremiumId: null,
      allowsDecision: false,
      requiresAmount: false,
    });
  });

  it('passes allowsDecision through', () => {
    const wire: TransitionOutWire = {
      id: 'tr1',
      fromStateId: 's1',
      toStateId: 's2',
      label: { de: 'Bewilligen' },
      allowsDecision: true,
    };
    expect(mapTransition(wire, 'de').allowsDecision).toBe(true);
  });

  it('passes the agenda action through', () => {
    const wire: TransitionOutWire = {
      id: 'tr1',
      fromStateId: 's1',
      toStateId: 's2',
      label: { de: 'Auf Tagesordnung' },
      addsToAgenda: true,
      agendaGremiumId: 'g1',
    };
    const view = mapTransition(wire, 'de');
    expect(view.addsToAgenda).toBe(true);
    expect(view.agendaGremiumId).toBe('g1');
  });

  it('passes the transition color through (and defaults to null)', () => {
    const wire: TransitionOutWire = {
      id: 'tr1',
      fromStateId: 's1',
      toStateId: 's2',
      label: { de: 'Annehmen' },
      color: '#16a34a',
    };
    expect(mapTransition(wire, 'de').color).toBe('#16a34a');
  });
});

describe('mapApplicationCreated', () => {
  it('unwraps applicationId', () => {
    expect(mapApplicationCreated({ applicationId: 'a1' })).toEqual({ applicationId: 'a1' });
  });
});

describe('toApplicationCreateBody', () => {
  it('builds the camelCase request body', () => {
    const input: NewApplication = {
      typeId: 't1',
      data: { title: 'Fest' },
      applicantEmail: 'a@b.de',
      applicantName: 'Max',
      lang: 'de',
      altcha: 'sol',
    };
    expect(toApplicationCreateBody(input)).toEqual({
      typeId: 't1',
      data: { title: 'Fest' },
      applicantEmail: 'a@b.de',
      applicantName: 'Max',
      lang: 'de',
      altcha: 'sol',
    });
  });

  it('defaults an omitted applicantName to null', () => {
    const input: NewApplication = {
      typeId: 't1',
      data: {},
      applicantEmail: 'a@b.de',
      lang: 'en',
      altcha: 'sol',
    };
    const body = toApplicationCreateBody(input);
    expect(body.applicantName).toBeNull();
  });

  it('sends the draft uploads only with ids and a token', () => {
    const base: NewApplication = { typeId: 't1', data: {}, lang: 'de' };
    expect(
      toApplicationCreateBody({ ...base, attachmentIds: ['d1'], draftToken: 'tok' }),
    ).toMatchObject({ attachmentIds: ['d1'], draftToken: 'tok' });
    expect(toApplicationCreateBody({ ...base, attachmentIds: [], draftToken: 'tok' })).not.toHaveProperty(
      'draftToken',
    );
    expect(toApplicationCreateBody({ ...base, attachmentIds: ['d1'], draftToken: null })).not.toHaveProperty(
      'attachmentIds',
    );
  });
});

describe('mapVersion', () => {
  it('passes a null diff through (e.g. the first version)', () => {
    const wire: VersionOutWire = {
      version: 1,
      data: { title: 'Alt' },
      diff: null,
      changedBy: null,
      at: '2026-06-01T10:00:00Z',
    };
    const v = mapVersion(wire);
    expect(v.diff).toBeNull();
    expect(v.changedBy).toBeNull();
    expect(v.changedByInfo).toBeNull();
    expect(v.data).toEqual({ title: 'Alt' });
  });

  it('flattens the diff maps into keyed lists', () => {
    const wire: VersionOutWire = {
      version: 2,
      data: { title: 'Neu', note: 'x' },
      diff: {
        added: { note: 'x' },
        removed: { obsolete: 'y' },
        changed: { title: { old: 'Alt', new: 'Neu' } },
      },
      changedBy: 'Mia',
      at: '2026-06-02T10:00:00Z',
    };
    const v = mapVersion(wire);
    expect(v.diff?.added).toEqual([{ key: 'note', value: 'x' }]);
    expect(v.diff?.removed).toEqual([{ key: 'obsolete', value: 'y' }]);
    expect(v.diff?.changed).toEqual([{ key: 'title', old: 'Alt', new: 'Neu' }]);
  });

  it('tolerates missing diff sub-maps', () => {
    const wire = {
      version: 3,
      data: {},
      diff: { added: { a: 1 } },
      at: '2026-06-03T10:00:00Z',
    } as unknown as VersionOutWire;
    const v = mapVersion(wire);
    expect(v.diff?.added).toEqual([{ key: 'a', value: 1 }]);
    expect(v.diff?.removed).toEqual([]);
    expect(v.diff?.changed).toEqual([]);
    expect(v.changedKeys).toEqual([]);
  });

  it('maps the metadata view of the applicant without values', () => {
    const wire: VersionOutWire = {
      version: 2,
      data: null,
      diff: null,
      changedKeys: ['note', 'title'],
      changedBy: 'StuPa',
      at: '2026-06-02T10:00:00Z',
    };
    const v = mapVersion(wire);
    expect(v.data).toEqual({});
    expect(v.diff).toBeNull();
    expect(v.changedKeys).toEqual(['note', 'title']);
    expect(v.changedBy).toBe('StuPa');
  });
});

describe('mapAttachment', () => {
  const base: AttachmentOutWire = {
    id: 'att-1',
    filename: 'plan.pdf',
    mime: 'application/pdf',
    size: 2048,
    scanned: false,
  };

  it('maps the wire attachment', () => {
    const a = mapAttachment({ ...base });
    expect(a.filename).toBe('plan.pdf');
  });

  it('derives scanState=scanning while the scan is pending', () => {
    expect(mapAttachment(base).scanState).toBe('scanning');
  });

  it('derives scanState=clean once scanned=true', () => {
    expect(mapAttachment({ ...base, scanned: true }).scanState).toBe('clean');
  });
});

describe('mapSignedUrl', () => {
  it('passes the url and expiry through', () => {
    expect(mapSignedUrl({ url: 'https://minio/x?sig=1', expiresIn: 60 })).toEqual({
      url: 'https://minio/x?sig=1',
      expiresIn: 60,
    });
  });
});

describe('mapMeeting', () => {
  it('maps the session state and normalises optional fields', () => {
    const wire: MeetingOutWire = {
      id: 'm-1',
      title: 'Sitzung',
      status: 'live',
      activeApplicationId: 'app-1',
      votes: [
        {
          id: 'v-1',
          applicationId: 'app-1',
          title: 'Antrag A',
          status: 'open',
          counts: { ja: 5 },
          leading: 'ja',
        },
      ],
      createdAt: '2026-06-12T17:00:00Z',
    };
    const m = mapMeeting(wire);
    expect(m.activeApplicationId).toBe('app-1');
    expect(m.currentAgendaItemId).toBeNull();
    expect(m.gremiumId).toBeNull();
    expect(m.protocolId).toBeNull();
    expect(m.votes).toHaveLength(1);
    expect(m.votes[0].result).toBeNull();
    expect(m.votes[0].closesAt).toBeNull();
  });

  it('defaults a missing vote list to an empty array', () => {
    const wire = {
      id: 'm-2',
      title: 'Leer',
      status: 'planned',
      createdAt: '2026-06-12T17:00:00Z',
    } as unknown as MeetingOutWire;
    expect(mapMeeting(wire).votes).toEqual([]);
  });

  it('maps the agenda summary and the real start, with defaults', () => {
    const base = {
      id: 'm-3',
      title: 'Sitzung',
      status: 'live',
      votes: [],
      createdAt: '2026-06-12T17:00:00Z',
    } as MeetingOutWire;
    const empty = mapMeeting(base);
    expect(empty.currentAgendaItem).toBeNull();
    expect(empty.agendaItemCount).toBe(0);
    expect(empty.startedAt).toBeNull();
    expect(empty.closedAt).toBeNull();
    const full = mapMeeting({
      ...base,
      currentAgendaItem: { position: 2, title: 'Haushalt' },
      agendaItemCount: 5,
      startedAt: '2026-06-12T17:04:00Z',
    });
    expect(full.currentAgendaItem).toEqual({ position: 2, title: 'Haushalt' });
    expect(full.agendaItemCount).toBe(5);
    expect(full.startedAt).toBe('2026-06-12T17:04:00Z');
  });
});

describe('mapProtocol', () => {
  it('derives isFinal from the status', () => {
    const wire: ProtocolOutWire = {
      id: 'p-1',
      meetingId: 'm-1',
      markdown: '# Titel',
      status: 'final',
      pdfUrl: 'https://example/p.pdf',
      sentAt: '2026-06-12T19:00:00Z',
    };
    const p = mapProtocol(wire);
    expect(p.isFinal).toBe(true);
    expect(p.pdfUrl).toBe('https://example/p.pdf');
  });

  it('treats a draft as not final and normalises missing fields', () => {
    const p = mapProtocol({
      id: 'p-2',
      meetingId: 'm-1',
      markdown: '',
      status: 'draft',
    } as ProtocolOutWire);
    expect(p.isFinal).toBe(false);
    expect(p.pdfUrl).toBeNull();
    expect(p.sentAt).toBeNull();
    expect(p.publicWithheld).toBe(false);
    expect(p.gremiumProtocolsPublic).toBe(false);
  });

  it('marks a rendering protocol as locked but not final, and keeps publicPdfUrl', () => {
    const p = mapProtocol({
      id: 'p-3',
      meetingId: 'm-1',
      markdown: '# x',
      status: 'rendering',
      publicPdfUrl: 'https://example/public.pdf',
    } as ProtocolOutWire);
    expect(p.isFinal).toBe(false);
    expect(p.isLocked).toBe(true);
    expect(p.publicPdfUrl).toBe('https://example/public.pdf');
  });

  it('treats a draft as unlocked', () => {
    const p = mapProtocol({
      id: 'p-4',
      meetingId: 'm-1',
      markdown: '',
      status: 'draft',
    } as ProtocolOutWire);
    expect(p.isLocked).toBe(false);
    expect(p.publicPdfUrl).toBeNull();
  });
});

describe('mapMeetingVote', () => {
  it('keeps the proposal and the repeat link', () => {
    const v = mapMeetingVote({
      id: 'v-3',
      status: 'draft',
      proposal: { approvedAmount: null, conditions: ['x'] },
      repeatOfId: 'v-1',
    } as MeetingVoteOutWire);
    expect(v.proposal).toEqual({ approvedAmount: null, conditions: ['x'] });
    expect(v.repeatOfId).toBe('v-1');
    expect(v.attempt).toBe(2);
    expect(mapMeetingVote({ id: 'v-4', status: 'draft', repeatOfId: 'v-1', attempt: 3 } as MeetingVoteOutWire).attempt).toBe(3);
  });

  it('maps every field through and normalises the null/0/true defaults', () => {
    const minimal = { id: 'v-1', status: 'draft' } as MeetingVoteOutWire;
    expect(mapMeetingVote(minimal)).toEqual({
      id: 'v-1',
      applicationId: null,
      agendaItemId: null,
      title: null,
      question: null,
      options: [],
      status: 'draft',
      result: null,
      counts: null,
      leading: null,
      closesAt: null,
      voted: 0,
      present: 0,
      revealed: true,
      failedReason: null,
      myBallot: null,
      majorityRule: 'simple',
      secret: false,
      quorum: null,
      openedAt: null,
      closedAt: null,
      guestsVote: false,
      presentMembers: null,
      presentGuests: null,
    });
  });

  it('keeps explicitly supplied values (incl. revealed=false and a failedReason)', () => {
    const wire: MeetingVoteOutWire = {
      id: 'v-2',
      applicationId: 'app-1',
      agendaItemId: 'ag-1',
      title: 'Antrag A',
      question: 'Beschluss?',
      options: ['ja', 'nein'],
      status: 'closed',
      result: 'rejected',
      counts: { ja: 1, nein: 9 },
      leading: 'nein',
      closesAt: '2026-06-12T19:00:00Z',
      voted: 10,
      present: 12,
      revealed: false,
      failedReason: 'majority',
    };
    const v = mapMeetingVote(wire);
    expect(v.revealed).toBe(false);
    expect(v.failedReason).toBe('majority');
    expect(v.options).toEqual(['ja', 'nein']);
    expect(v.voted).toBe(10);
    expect(v.present).toBe(12);
    expect(v.result).toBe('rejected');
  });

  it('keeps the rules and the times of the vote for the vote card', () => {
    const wire = {
      id: 'v-4',
      status: 'open',
      majorityRule: 'two_thirds',
      secret: true,
      quorum: { type: 'count', value: 12 },
      openedAt: '2026-06-12T16:48:00Z',
      closedAt: null,
    } as MeetingVoteOutWire;
    const v = mapMeetingVote(wire);
    expect(v.majorityRule).toBe('two_thirds');
    expect(v.secret).toBe(true);
    expect(v.quorum).toEqual({ type: 'count', value: 12 });
    expect(v.openedAt).toBe('2026-06-12T16:48:00Z');
    expect(v.closedAt).toBeNull();
  });

  it('keeps the own ballot of the caller', () => {
    const wire = {
      id: 'v-3',
      status: 'open',
      myBallot: { cast: true, choice: 'ja' },
    } as MeetingVoteOutWire;
    expect(mapMeetingVote(wire).myBallot).toEqual({ cast: true, choice: 'ja' });
  });
});

describe('mapMeeting permission flags', () => {
  const base = {
    id: 'm-1',
    title: 'Sitzung',
    status: 'live',
    votes: [],
    createdAt: '2026-06-12T17:00:00Z',
  } as MeetingOutWire;

  it('derives canWrite from canControl when canWrite is absent', () => {
    const m = mapMeeting({ ...base, canControl: true });
    expect(m.canWrite).toBe(true);
    expect(m.canControl).toBe(true);
  });

  it('prefers an explicit canWrite and falls canControl back to it', () => {
    const m = mapMeeting({ ...base, canWrite: true });
    expect(m.canWrite).toBe(true);
    expect(m.canControl).toBe(true);
  });

  it('defaults all permission flags to false when nothing is supplied', () => {
    const m = mapMeeting(base);
    expect(m.canWrite).toBe(false);
    expect(m.canControl).toBe(false);
    expect(m.canManage).toBe(false);
    expect(m.canManageVotes).toBe(false);
    expect(m.canVote).toBe(false);
    expect(m.canFinalize).toBe(false);
    expect(m.isProtokollant).toBe(false);
    expect(m.keeperPeriods).toEqual([]);
    expect(m.plannedHandover).toBeNull();
  });

  it('passes the keeper periods and the planned handover through', () => {
    const period = {
      principalId: 'p-1',
      name: 'Anna',
      fromAt: '2026-06-20T16:00:00Z',
      toAt: null,
      fromAgendaItemId: 't-1',
      toAgendaItemId: null,
      fromPosition: 1,
      toPosition: null,
    };
    const planned = { ...period, principalId: 'p-2', name: 'Bert', fromAt: null };
    const m = mapMeeting({ ...base, keeperPeriods: [period], plannedHandover: planned });
    expect(m.keeperPeriods).toEqual([period]);
    expect(m.plannedHandover).toEqual(planned);
  });

  it('passes through all the explicit camelCase flags and names', () => {
    const m = mapMeeting({
      ...base,
      date: '2026-06-20',
      startTime: '18:00',
      endTime: '20:00',
      gremiumId: 'g-1',
      gremiumName: 'STUPA',
      protocolId: 'p-1',
      protokollantId: 'p-9',
      protokollantName: 'Mia',
      isProtokollant: true,
      canControl: true,
      canManage: true,
      canManageVotes: true,
      canVote: true,
      canFinalize: true,
    });
    expect(m.date).toBe('2026-06-20');
    expect(m.startTime).toBe('18:00');
    expect(m.endTime).toBe('20:00');
    expect(m.gremiumName).toBe('STUPA');
    expect(m.protokollantName).toBe('Mia');
    expect(m.isProtokollant).toBe(true);
    expect(m.canManage).toBe(true);
    expect(m.canManageVotes).toBe(true);
    expect(m.canVote).toBe(true);
    expect(m.canFinalize).toBe(true);
  });
});

describe('mapper null/??-branch fills', () => {
  it('mapState: null color and an explicit non-default kind', () => {
    const s = mapState(
      { id: 's', key: 'k', label: { de: 'L' }, color: null, editAllowed: false, kind: 'vote' },
      'de',
    );
    expect(s?.color).toBeNull();
    expect(s?.kind).toBe('vote');
  });

  it('mapApplicant: null email/name and explicit anonymized=true', () => {
    const view = mapApplication(
      {
        id: 'a',
        typeId: 't',
        data: {},
        version: 1,
        createdAt: '2026-06-05T10:00:00Z',
        updatedAt: '2026-06-05T10:00:00Z',
        applicant: {} as { anonymized?: boolean },
        canEdit: true,
        canEditLocked: true,
        isOwner: true,
      } as ApplicationOutWire,
      'de',
    );
    expect(view.applicant).toEqual({ email: null, name: null, anonymized: false });
    expect(view.canEdit).toBe(true);
    expect(view.canEditLocked).toBe(true);
    expect(view.isOwner).toBe(true);
    expect(view.budgetId).toBeNull();
  });

  it('mapApplication: missing data normalises to {}', () => {
    const view = mapApplication(
      {
        id: 'a',
        typeId: 't',
        version: 1,
        createdAt: '2026-06-05T10:00:00Z',
        updatedAt: '2026-06-05T10:00:00Z',
      } as unknown as ApplicationOutWire,
      'de',
    );
    expect(view.data).toEqual({});
  });

  it('mapApplicationListItem: title + null amount/currency normalise', () => {
    const view = mapApplicationListItem(
      {
        id: 'a',
        typeId: 't',
        title: 'Titel',
        createdAt: '2026-06-05T10:00:00Z',
        updatedAt: '2026-06-05T10:00:00Z',
      } as ApplicationListItemWire,
      'de',
    );
    expect(view.title).toBe('Titel');
    expect(view.amount).toBeNull();
    expect(view.currency).toBeNull();
  });

  it('mapVersion: missing data normalises to {}', () => {
    const v = mapVersion({
      version: 1,
      diff: null,
      at: '2026-06-01T10:00:00Z',
    } as unknown as VersionOutWire);
    expect(v.data).toEqual({});
  });

  it('mapVersion: diff missing the added map normalises added to []', () => {
    const v = mapVersion({
      version: 2,
      data: {},
      diff: { removed: { x: 1 }, changed: {} },
      at: '2026-06-03T10:00:00Z',
    } as unknown as VersionOutWire);
    expect(v.diff?.added).toEqual([]);
    expect(v.diff?.removed).toEqual([{ key: 'x', value: 1 }]);
  });

  it('mapProtocol: missing markdown normalises to empty string', () => {
    const p = mapProtocol({
      id: 'p',
      meetingId: 'm',
      status: 'draft',
    } as unknown as ProtocolOutWire);
    expect(p.markdown).toBe('');
  });

  it('toApplicationCreateBody: omitted applicantEmail/altcha default to null', () => {
    const body = toApplicationCreateBody({
      typeId: 't',
      data: { x: 1 },
      lang: 'de',
    } as NewApplication);
    expect(body.applicantEmail).toBeNull();
    expect(body.altcha).toBeNull();
    expect(body.data).toEqual({ x: 1 });
  });
});

describe('mapMeetingPage', () => {
  it('maps each meeting item and passes nextCursor through', () => {
    const wire: MeetingPageWire = {
      items: [
        {
          id: 'm-1',
          title: 'Sitzung',
          status: 'planned',
          votes: [],
          createdAt: '2026-06-12T17:00:00Z',
        },
      ],
      nextCursor: 'cur-2',
    };
    const page = mapMeetingPage(wire);
    expect(page.items).toHaveLength(1);
    expect(page.items[0].id).toBe('m-1');
    expect(page.nextCursor).toBe('cur-2');
  });

  it('defaults a missing items list to [] and a missing cursor to null', () => {
    const page = mapMeetingPage({} as MeetingPageWire);
    expect(page.items).toEqual([]);
    expect(page.nextCursor).toBeNull();
  });
});

describe('messageFiles', () => {
  it('sends nothing without files, else the ids and the token', () => {
    expect(messageFiles(undefined)).toEqual({});
    expect(messageFiles({})).toEqual({});
    expect(messageFiles({ attachmentIds: [], draftToken: 'tok' })).toEqual({});
    expect(messageFiles({ attachmentIds: ['a'] })).toEqual({ attachmentIds: ['a'], draftToken: null });
    expect(messageFiles({ attachmentIds: ['a'], draftToken: 'tok' })).toEqual({ attachmentIds: ['a'], draftToken: 'tok' });
  });
});

describe('mapper flag branches', () => {
  it('keeps the terminal and denied flags of a state', () => {
    expect(mapState({ ...STATE, isTerminal: true, isDenied: true }, 'de')).toMatchObject({
      isTerminal: true,
      isDenied: true,
    });
  });

  it('keeps a transition into a terminal state', () => {
    const wire = {
      id: 'tr1',
      fromStateId: 's1',
      toStateId: 's2',
      label: { de: 'Ablehnen' },
      toTerminal: true,
    } as TransitionOutWire;
    expect(mapTransition(wire, 'de').toTerminal).toBe(true);
  });

  it('sends the predecessor of a new application', () => {
    const input: NewApplication = {
      typeId: 't1',
      data: {},
      applicantEmail: 'a@b.de',
      lang: 'de',
      predecessorId: 'p1',
    };
    expect(toApplicationCreateBody(input).predecessorId).toBe('p1');
  });

  it('maps a bulk target with its colour and amounts', () => {
    expect(
      mapBulkOption(
        { toStateId: 's2', label: { de: 'Genehmigt' }, color: '#0a0', approves: true, amounts: [] },
        'de',
      ),
    ).toEqual({
      toStateId: 's2',
      label: 'Genehmigt',
      color: '#0a0',
      approves: true,
      amounts: [],
      applicationIds: [],
    });
    expect(mapBulkOption({ toStateId: 's2', label: { de: 'X' } }, 'de')).toEqual({
      toStateId: 's2',
      label: 'X',
      color: null,
      approves: false,
      amounts: [],
      applicationIds: [],
    });
    expect(
      mapBulkOption({ toStateId: 's3', label: { de: 'Y' }, applicationIds: ['a-1'] }, 'de').applicationIds,
    ).toEqual(['a-1']);
  });
});
