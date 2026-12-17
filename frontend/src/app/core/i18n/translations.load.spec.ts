/**
 * The app loads the DE and EN catalogs from the server (spec 003700). `setup-jest.ts`
 * registers them for every other spec, so these tests load a fresh copy of the module to
 * see the state before the first load.
 */
type Module = typeof import('./translations');

function fresh(): Module {
  let mod!: Module;
  jest.isolateModules(() => {
    mod = jest.requireActual<Module>('./translations');
  });
  return mod;
}

const TEXTS: Record<string, Record<string, string>> = {
  '/api/i18n/catalog/de': { 'action.login': 'Anmelden' },
  '/api/i18n/catalog/en': { 'action.login': 'Sign in' },
};

function serve(status = 200): jest.Mock {
  const fetchMock = jest.fn((url: string) =>
    Promise.resolve({ ok: status === 200, status, json: () => Promise.resolve(TEXTS[url]) }),
  );
  Object.defineProperty(globalThis, 'fetch', { value: fetchMock, configurable: true, writable: true });
  return fetchMock;
}

describe('loadCatalog', () => {
  it('starts empty and fills DE and EN from the server, DE into the object others hold', async () => {
    const fetchMock = serve();
    const mod = fresh();
    expect(mod.isCatalogLoaded('de')).toBe(false);
    expect(mod.de['action.login']).toBeUndefined();
    const held = mod.de;
    await mod.loadCatalog('de');
    expect(fetchMock).toHaveBeenCalledWith('/api/i18n/catalog/de', { credentials: 'same-origin' });
    expect(mod.isCatalogLoaded('de')).toBe(true);
    expect(held['action.login']).toBe('Anmelden');
    expect(mod.CATALOG.de).toBe(held);
    expect(mod.isCatalogLoaded('en')).toBe(false);
    expect(mod.CATALOG.en['action.login']).toBeUndefined();

    await mod.loadCatalog('en');

    expect(mod.isCatalogLoaded('en')).toBe(true);
    expect(mod.CATALOG.en['action.login']).toBe('Sign in');
  });

  it('shares a running load and resolves at once for a loaded locale', async () => {
    const fetchMock = serve();
    const mod = fresh();
    const first = mod.loadCatalog('de');
    expect(mod.loadCatalog('de')).toBe(first);
    await first;
    await expect(mod.loadCatalog('de')).resolves.toBeUndefined();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('rejects and keeps the catalog when the server fails', async () => {
    serve(503);
    const mod = fresh();
    await expect(mod.loadCatalog('en')).rejects.toThrow('catalog en: HTTP 503');
    expect(mod.isCatalogLoaded('en')).toBe(false);
    expect(mod.CATALOG.en).toEqual({});
  });

  it('takes the texts of the mock when it answers, without a request', async () => {
    const fetchMock = serve();
    jest.doMock('./mock-catalog', () => ({
      mockCatalog: () => Promise.resolve({ 'action.login': 'Mock' }),
    }));
    try {
      const mod = fresh();
      await mod.loadCatalog('en');
      expect(fetchMock).not.toHaveBeenCalled();
      expect(mod.CATALOG.en['action.login']).toBe('Mock');
    } finally {
      jest.dontMock('./mock-catalog');
    }
  });
});
