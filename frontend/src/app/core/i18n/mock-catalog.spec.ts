import { mockCatalog as prodMockCatalog } from './mock-catalog';
import { mockCatalog } from './mock-catalog.dev';

describe('mockCatalog', () => {
  const w = window as Window & { __USE_MOCK_API__?: boolean };
  afterEach(() => delete w.__USE_MOCK_API__);

  it('answers nothing in a production build', () => {
    w.__USE_MOCK_API__ = true;
    expect(prodMockCatalog('de')).toBeNull();
  });

  it('answers nothing in a dev build without the mock', () => {
    expect(mockCatalog('de')).toBeNull();
  });

  it('reads the backend files in the mock mode of a dev build', async () => {
    w.__USE_MOCK_API__ = true;
    expect((await mockCatalog('de'))?.['action.login']).toBe('Anmelden');
    expect((await mockCatalog('en'))?.['action.login']).toBe('Sign in');
  });
});
