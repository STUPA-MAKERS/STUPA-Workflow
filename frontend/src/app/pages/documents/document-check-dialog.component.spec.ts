import { provideRouter } from '@angular/router';
import { render } from '@testing-library/angular';
import type { FileCheck } from '@core/api/documents.service';
import { DocumentCheckDialogComponent } from './document-check-dialog.component';

const KEY = '11qYAYKxCrfVS/7TyWQHOg7hcvPapiMlrwIaaPcHURo=';

const check = (over: Partial<FileCheck> = {}): FileCheck => ({
  signature: 'valid',
  signer: { name: 'workflow', key: KEY, own: true },
  sameFile: null,
  document: null,
  type: null,
  possible: true,
  refusal: null,
  ...over,
});

async function setup(value: FileCheck | null, canUpload = true) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(DocumentCheckDialogComponent, {
    providers: [provideRouter([])],
    inputs: { check: value, canUpload },
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const rows = (part: 'signature' | 'workflow') =>
    cmp[part]().map((r: { key: string; value: string; status?: { label: string; kind: string } }) => [
      r.key,
      r.status ? `${r.status.label}:${r.status.kind}` : r.value,
    ]);
  return { ...view, cmp, rows };
}

describe('DocumentCheckDialogComponent', () => {
  it('shows nothing without a check', async () => {
    const { cmp } = await setup(null);
    expect(cmp.signature()).toEqual([]);
    expect(cmp.workflow()).toEqual([]);
  });

  /** (spec 003475, 003476, 003479): the own key shows its first 8 characters in the accent tone. */
  it('names this platform and its key', async () => {
    const { rows } = await setup(check());
    expect(rows('signature')).toEqual([
      ['state', 'Signatur gültig'],
      ['signer', 'Diese Plattform'],
      ['key', '11qYAYKx:accent'],
      ['fullKey', KEY],
    ]);
    expect(rows('workflow')).toEqual([
      ['same', 'Nein'],
      ['document', 'Nein'],
      ['type', 'Nicht erkannt'],
      ['edition', 'Nicht erkannt'],
    ]);
  });

  /** (spec 003475): a foreign key is neutral and shows the key name. */
  it('names a foreign signer by its key name', async () => {
    const { rows } = await setup(check({ signer: { name: 'other', key: KEY, own: false } }));
    expect(rows('signature').slice(1, 3)).toEqual([
      ['signer', 'other'],
      ['key', '11qYAYKx:neutral'],
    ]);
  });

  /** (spec 003478): an unknown key shows the name as unverified and no key characters. */
  it('shows an unknown key as unverified', async () => {
    const { rows } = await setup(
      check({ signature: 'unknown_key', signer: { name: 'fremd', key: null, own: false } }),
    );
    expect(rows('signature')).toEqual([
      ['state', 'Schlüssel unbekannt'],
      ['signer', 'fremd:warn'],
    ]);
  });

  /** (spec 003479): an invalid signature shows the 8 characters without the own tone. */
  it('shows the key of an invalid signature in the neutral tone', async () => {
    const { rows } = await setup(check({ signature: 'invalid', possible: false }));
    expect(rows('signature').slice(0, 3)).toEqual([
      ['state', 'Signatur ungültig'],
      ['signer', 'Diese Plattform'],
      ['key', '11qYAYKx:neutral'],
    ]);
  });

  it('shows a file without a signature', async () => {
    const { rows } = await setup(check({ signature: 'absent', signer: null }));
    expect(rows('signature')).toEqual([['state', 'Ohne Signatur']]);
  });

  /** (spec 003476, 003479): a hit links to its document, else it only says that it exists. */
  it('links the same file and the document of the file', async () => {
    const { cmp, rows } = await setup(
      check({
        sameFile: { id: 'd-1', number: 'D-1', title: 'Antrag', version: 2 },
        document: { id: null, number: null, title: null, version: null },
        type: { key: 'ANT-01', title: 'Antrag', edition: '2026-12' },
      }),
    );
    expect(rows('workflow')).toEqual([
      ['same', 'D-1 · Antrag · v2'],
      ['document', 'Vorhanden'],
      ['type', 'Antrag (ANT-01)'],
      ['edition', '2026-12'],
    ]);
    expect(cmp.workflow()[0].link).toEqual(['/documents', 'd-1']);
    expect(cmp.workflow()[1].link).toBeUndefined();
  });

  /** (spec 003479): the upload is the main action for org.document.manage, off when it is not possible. */
  it('offers the upload only with the right and when it is possible', async () => {
    const { cmp, fixture } = await setup(check({ possible: false }));
    expect(cmp.actions().map((a: { key: string; disabled?: boolean }) => [a.key, !!a.disabled])).toEqual([
      ['cancel', false],
      ['upload', true],
    ]);
    fixture.componentRef.setInput('canUpload', false);
    expect(cmp.actions().map((a: { key: string }) => a.key)).toEqual(['cancel']);
  });

  it('emits the upload and the close', async () => {
    const { cmp } = await setup(check());
    const upload = jest.fn();
    const closed = jest.fn();
    cmp.upload.subscribe(upload);
    cmp.closed.subscribe(closed);
    cmp.onAction('upload');
    cmp.onAction('cancel');
    expect(upload).toHaveBeenCalledTimes(1);
    expect(closed).toHaveBeenCalledTimes(1);
  });
});
