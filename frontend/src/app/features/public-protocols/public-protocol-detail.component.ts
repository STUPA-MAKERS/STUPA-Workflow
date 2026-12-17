import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, map, of, switchMap, tap } from 'rxjs';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { MarkdownViewComponent } from '@shared/markdown/markdown-view.component';
import {
  EmptyStateComponent,
  ButtonLinkComponent,
  IconComponent,
  MEDIA,
  mediaQuery,
  NoteComponent,
  PageHeaderComponent,
  SkeletonComponent,
} from '@stupa-makers/ui-kit';
import type { PublicProtocolDetail, PublicTop } from './public-protocols.models';
import { PublicDecisionBoxComponent } from './public-decision-box.component';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { PublicProtocolsService } from './public-protocols.service';
import { topParts, useNoindex, type TopPart } from './public-protocols.util';
import { pageItemTitle } from '../../layout/page-title.service';
import { langAttr } from '@shared/forms/i18n-text';
import { detailStateOf } from '@shared/ui/load-state/detail-state';

/**
 * One public protocol (no login): the public version of a final
 * protocol. The head names the team, the meeting and the dates; the agenda shows the
 * full text of each public item as rendered Markdown with its decisions. A vote callout
 * in the text shows as the same decision box as a decision outside it. A non-public
 * item keeps its number and shows no title, text or decision. The pane shows no attendance
 * (spec 003502). The PDF is the public version, streamed by the API. The page is `noindex`.
 *
 * It is the detail pane of the protocols of a team (`/protocols/<id>?team=<id>`, spec 003502)
 * and follows the `id` of its route. An old link `/protocols/<id>` reads the protocol and
 * replaces the URL with `/protocols/<id>?team=<id>`; a protocol that is not public shows the
 * empty state there.
 */
@Component({
  selector: 'app-public-protocol-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    PublicDecisionBoxComponent,
    RouterLink,
    TranslatePipe,
    IconComponent,
    EmptyStateComponent,
    MarkdownViewComponent,
    NoteComponent,
    PageHeaderComponent,
    ButtonLinkComponent,
    SkeletonComponent,
  ],
  templateUrl: './public-protocol-detail.component.html',
  styleUrl: './public-protocol-detail.component.scss',
})
export class PublicProtocolDetailComponent {
  private readonly api = inject(PublicProtocolsService);
  private readonly files = inject(FileOpenService);
  private readonly i18n = inject(I18nService);
  /** On a phone the page header sits in the bar beside the back arrow, so the pane shows the title itself (spec 003522). */
  protected readonly phone = mediaQuery(MEDIA.phone);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  /** The protocol stands in the pane of the list of its team (spec 003502). */
  protected readonly pane = this.route.parent?.snapshot.queryParamMap.has('team') ?? false;

  protected readonly protocol = signal<PublicProtocolDetail | null>(null);
  /**
   * `lang` of the protocol text (the default language of the team) when it is not the
   * UI language (app spec 000523).
   */
  protected readonly textLang = computed(() => langAttr(this.protocol()?.lang, this.i18n.uiLocale()));
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal(false);
  protected readonly view = detailStateOf(this.loading, this.notFound, this.error, this.protocol);
  /** The images of the protocol stream through its public route, so no login is needed. */
  protected readonly imageSrc = computed(() => {
    const id = this.protocol()?.id;
    return id ? (image: string) => this.api.imageUrl(id, image) : null;
  });
  /** The embedded PDFs stream through their public route as well. */
  protected readonly documentSrc = computed(() => {
    const id = this.protocol()?.id;
    return id ? (doc: string) => this.api.documentUrl(id, doc) : null;
  });

  /** The text of each agenda item, split at the vote callouts of its decisions. */
  private readonly parts = computed(
    () =>
      new Map(
        (this.protocol()?.tops ?? []).map((top) => [
          top.number,
          top.markdown ? topParts(top.markdown, top.decisions) : [],
        ]),
      ),
  );

  protected partsOf(top: PublicTop): readonly TopPart[] {
    return this.parts().get(top.number) ?? [];
  }

  protected pdfUrl(p: PublicProtocolDetail): string {
    return this.api.pdfUrl(p.id);
  }

  /** The PDF opens in the file viewer (spec github.com/STUPA-MAKERS/ui-kit:001080); a click with a modifier keeps the link. */
  protected openPdf(event: MouseEvent, p: PublicProtocolDetail): void {
    this.files.click(event, { name: `${p.title}.pdf`, url: this.pdfUrl(p), kind: 'pdf' });
  }

  constructor() {
    pageItemTitle(() => this.protocol()?.title);
    useNoindex();
    this.route.paramMap
      .pipe(
        map((params) => String(params.get('id'))),
        tap(() => this.reset()),
        switchMap((id) =>
          this.api.detail(id).pipe(
            map((data) => ({ data, err: null as unknown })),
            catchError((err: unknown) => of({ data: null, err })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe(({ data, err }) => (data ? this.show(data) : this.fail(err)));
  }

  private reset(): void {
    this.loading.set(true);
    this.notFound.set(false);
    this.error.set(false);
  }

  private fail(err: unknown): void {
    this.protocol.set(null);
    this.loading.set(false);
    if (err instanceof HttpErrorResponse && err.status !== 404) {
      this.error.set(true);
    } else {
      this.notFound.set(true);
    }
  }

  private show(p: PublicProtocolDetail): void {
    if (!this.pane) {
      void this.router.navigate(['/protocols', p.id], { queryParams: { team: p.team.id }, replaceUrl: true });
      return;
    }
    this.protocol.set(p);
    this.loading.set(false);
  }
}
