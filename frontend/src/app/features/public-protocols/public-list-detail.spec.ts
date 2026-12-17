import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router } from '@angular/router';
import { Subject } from 'rxjs';
import type { ListDetailLayoutComponent } from '@stupa-makers/ui-kit';
import { publicListDetail } from './public-list';

function setup(collapsed: boolean, open: string | null) {
  const router = { events: new Subject(), navigate: jest.fn(() => Promise.resolve(true)) };
  const route = {
    snapshot: { firstChild: open ? { paramMap: new Map([['id', open]]) } : null },
  };
  TestBed.configureTestingModule({
    providers: [
      { provide: Router, useValue: router },
      { provide: ActivatedRoute, useValue: route },
    ],
  });
  const first = signal<string | null>(null);
  const layout = signal({ collapsed: signal(collapsed) } as unknown as ListDetailLayoutComponent);
  const detail = TestBed.runInInjectionContext(() => publicListDetail({ layout, first }));
  return { router, route, first, detail };
}

/** Side by side, the newest row opens at first (spec 003502, 003503). */
describe('publicListDetail', () => {
  it('opens the first row side by side once the list is read', () => {
    const { router, route, first, detail } = setup(false, null);
    TestBed.tick();
    expect(router.navigate).not.toHaveBeenCalled();
    first.set('p-9');
    TestBed.tick();
    expect(detail.split()).toBe(true);
    expect(router.navigate).toHaveBeenCalledWith(['p-9'], { relativeTo: route, replaceUrl: true, queryParamsHandling: 'preserve' });
  });

  it('keeps an open row and opens nothing on a phone', () => {
    const open = setup(false, 'p-2');
    open.first.set('p-9');
    TestBed.tick();
    expect(open.detail.selectedId()).toBe('p-2');
    expect(open.router.navigate).not.toHaveBeenCalled();
    TestBed.resetTestingModule();
    const phone = setup(true, null);
    phone.first.set('p-9');
    TestBed.tick();
    expect(phone.router.navigate).not.toHaveBeenCalled();
    phone.detail.toList();
    expect(phone.router.navigate).toHaveBeenCalledWith(['.'], { relativeTo: phone.route, queryParamsHandling: 'preserve' });
  });
});
