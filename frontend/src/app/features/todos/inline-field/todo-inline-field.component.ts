import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  afterNextRender,
  input,
  model,
  output,
  viewChild,
} from '@angular/core';

/**
 * The field that renames a to-do title or a checklist item in place (spec 003297). It takes
 * the font of its host, wraps a long text over several lines and grows with it. It gets the
 * focus with the cursor at the end. `Enter` commits, `Escape` cancels, a blur leaves; the
 * host decides what each one does. A line break never enters the text.
 */
@Component({
  selector: 'app-todo-inline-field',
  templateUrl: './todo-inline-field.component.html',
  styleUrl: './todo-inline-field.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TodoInlineFieldComponent {
  readonly value = model('');
  readonly label = input.required<string>();
  readonly maxlength = input(300);
  readonly enterHint = input<'done' | 'enter'>('done');
  readonly testId = input<string | null>(null);

  readonly committed = output<void>();
  readonly cancelled = output<void>();
  readonly left = output<void>();

  private readonly box = viewChild.required<ElementRef<HTMLTextAreaElement>>('box');

  constructor() {
    afterNextRender(() => {
      const el = this.box().nativeElement;
      this.fit(el);
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
    });
  }

  onInput(el: HTMLTextAreaElement): void {
    const text = el.value.replace(/[\r\n]+/g, ' ');
    if (text !== el.value) el.value = text;
    this.value.set(text);
    this.fit(el);
  }

  onEnter(event: Event): void {
    event.preventDefault();
    this.committed.emit();
  }

  onEscape(event: Event): void {
    event.preventDefault();
    event.stopPropagation();
    this.cancelled.emit();
  }

  /** A browser without `field-sizing: content` grows the field by its scroll height. */
  private fit(el: HTMLTextAreaElement): void {
    if (typeof CSS !== 'undefined' && CSS.supports?.('field-sizing', 'content')) return;
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight}px`;
  }
}
