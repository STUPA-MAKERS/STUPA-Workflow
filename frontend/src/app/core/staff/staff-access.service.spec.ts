import { HttpClient } from '@angular/common/http';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { AuthService } from '@core/auth/auth.service';
import { FeatureService } from '@core/features/feature.service';
import { of, throwError } from 'rxjs';
import { ME } from '../../../testing/staff-fixtures';
import { StaffAccessService } from './staff-access.service';

function setup(me: jest.Mock, on = true, signedIn = true) {
  const authed = signal(signedIn);
  TestBed.configureTestingModule({
    providers: [
      { provide: HttpClient, useValue: { get: me } },
      { provide: AuthService, useValue: { isAuthenticated: authed } },
      { provide: FeatureService, useValue: { isOn: () => on } },
    ],
  });
  const service = TestBed.inject(StaffAccessService);
  TestBed.tick();
  return { service, authed };
}

describe('StaffAccessService (spec 003632)', () => {
  it('gives the page to a person with an employment or a key to approve or to manage', () => {
    const me = jest.fn(() => of(ME));
    const { service } = setup(me);
    expect(me).toHaveBeenCalledWith('/api/staff/me');
    expect(service.me()).toEqual(ME);
    expect(service.hasPage()).toBe(true);
  });

  it('gives no page to a holder of only the key to view absences', () => {
    const { service } = setup(jest.fn(() => of({ ...ME, employment: null })));
    expect(service.hasPage()).toBe(false);
  });

  it.each([
    [{ ...ME, employment: null, approves: true }],
    [{ ...ME, employment: null, manages: true }],
  ])('gives the page for a key alone', (me) => {
    expect(setup(jest.fn(() => of(me))).service.hasPage()).toBe(true);
  });

  it('reads nothing while the feature is off or nobody is signed in, and forgets after a sign-out', () => {
    const off = jest.fn(() => of(ME));
    expect(setup(off, false).service.hasPage()).toBe(false);
    expect(off).not.toHaveBeenCalled();
    TestBed.resetTestingModule();
    const me = jest.fn(() => of(ME));
    const { service, authed } = setup(me, true, false);
    expect(me).not.toHaveBeenCalled();
    authed.set(true);
    TestBed.tick();
    expect(service.hasPage()).toBe(true);
    authed.set(false);
    TestBed.tick();
    expect(service.me()).toBeNull();
  });

  it('reads a 404 as no access', () => {
    const { service } = setup(jest.fn(() => throwError(() => ({ status: 404 }))));
    expect(service.me()).toBeNull();
    expect(service.hasPage()).toBe(false);
  });
});
