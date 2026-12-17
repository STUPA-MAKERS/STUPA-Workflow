import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { EMPTY, Subject, throwError } from 'rxjs';
import { reads } from './staff-resource';

describe('reads (spec 002003)', () => {
  function setup<T>(stream: (id: number) => Subject<T>) {
    const id = signal(1);
    const read = TestBed.runInInjectionContext(() =>
      reads({ params: () => id(), stream: ({ params }) => stream(params) }),
    );
    TestBed.tick();
    return { id, read };
  }

  it('keeps the last answer while it reads again, and drops the answer of an older read', () => {
    const answers = [new Subject<string>(), new Subject<string>(), new Subject<string>()];
    const asked: number[] = [];
    const { id, read } = setup((n) => {
      asked.push(n);
      return answers[asked.length - 1];
    });
    expect(read.isLoading()).toBe(true);
    expect(read.value()).toBeUndefined();
    answers[0].next('first');
    expect(read.value()).toBe('first');
    expect(read.isLoading()).toBe(false);

    id.set(2);
    TestBed.tick();
    expect(read.isLoading()).toBe(true);
    expect(read.value()).toBe('first');
    expect(answers[0].observed).toBe(false);

    read.reload();
    TestBed.tick();
    answers[1].next('late');
    expect(read.value()).toBe('first');
    answers[2].next('third');
    expect(read.value()).toBe('third');
    expect(asked).toEqual([1, 2, 2]);
  });

  it('has no answer after an error, and reads again on reload', () => {
    const streams = [throwError(() => null), throwError(() => new Error('no')), EMPTY];
    const calls = { count: 0 };
    const read = TestBed.runInInjectionContext(() =>
      reads({ params: () => 1, stream: () => streams[calls.count++] }),
    );
    TestBed.tick();
    expect(read.error()).toBe(true);
    expect(read.value()).toBeUndefined();
    expect(read.isLoading()).toBe(false);
    read.reload();
    TestBed.tick();
    expect(read.error()).toBeInstanceOf(Error);
    read.reload();
    TestBed.tick();
    expect(read.error()).toBeUndefined();
    expect(read.isLoading()).toBe(false);
  });
});
