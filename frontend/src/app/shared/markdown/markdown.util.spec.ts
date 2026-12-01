import { documentIdsIn, hasOpenBlackout, markdownToSafeHtml } from './markdown.util';

describe('markdownToSafeHtml', () => {
  it('escapes raw HTML before rendering (XSS-safe)', () => {
    const html = markdownToSafeHtml('<script>alert(1)</script>');
    expect(html).not.toContain('<script>');
    expect(html).toContain('&lt;script&gt;');
  });

  it('preserves single line breaks inside a paragraph as <br>', () => {
    expect(markdownToSafeHtml('Zeile 1\nZeile 2')).toBe('<p>Zeile 1<br>Zeile 2</p>');
  });

  it('splits paragraphs on blank lines', () => {
    expect(markdownToSafeHtml('Absatz 1\n\nAbsatz 2')).toBe('<p>Absatz 1</p>\n<p>Absatz 2</p>');
  });

  it('renders bold, italic and inline code', () => {
    const html = markdownToSafeHtml('**fett** und *kursiv* und `code`');
    expect(html).toContain('<strong>fett</strong>');
    expect(html).toContain('<em>kursiv</em>');
    expect(html).toContain('<code>code</code>');
  });

  it('does not apply markup inside code spans', () => {
    expect(markdownToSafeHtml('`**nicht fett**`')).toContain('<code>**nicht fett**</code>');
  });

  it('renders http links with rel=noopener and rejects other protocols', () => {
    const ok = markdownToSafeHtml('[Seite](https://example.org/a?b=1&c=2)');
    expect(ok).toContain('<a href="https://example.org/a?b=1&amp;c=2"');
    expect(ok).toContain('rel="noopener noreferrer"');
    const bad = markdownToSafeHtml('[x](javascript:alert(1))');
    expect(bad).not.toContain('<a ');
  });

  it('renders unordered and ordered lists', () => {
    expect(markdownToSafeHtml('- a\n- b')).toBe('<ul><li>a</li><li>b</li></ul>');
    expect(markdownToSafeHtml('1. a\n2. b')).toBe('<ol><li>a</li><li>b</li></ol>');
  });

  it('renders headings shifted down to h4–h6', () => {
    expect(markdownToSafeHtml('# Titel')).toBe('<h4>Titel</h4>');
    expect(markdownToSafeHtml('### Klein')).toBe('<h6>Klein</h6>');
  });

  it('renders quotes and fenced code blocks', () => {
    expect(markdownToSafeHtml('> Zitat')).toBe('<blockquote><p>Zitat</p></blockquote>');
    expect(markdownToSafeHtml('```\ncode <x>\n```')).toBe('<pre><code>code &lt;x&gt;</code></pre>');
  });

  it('renders the blocks inside a quote: paragraphs, headings, lists and a nested quote', () => {
    expect(markdownToSafeHtml('> Hallo,\n>\n> ## Termin\n> - eins\n> > alt')).toBe(
      '<blockquote><p>Hallo,</p>\n<h5>Termin</h5>\n<ul><li>eins</li></ul>\n' +
        '<blockquote><p>alt</p></blockquote></blockquote>',
    );
  });

  it('shows an escaped character as it is and a trailing backslash as a line break', () => {
    expect(markdownToSafeHtml('\\*kein\\* \\[Link\\](x) a\\\\b \\<')).toBe(
      '<p>*kein* [Link](x) a\\b &lt;</p>',
    );
    expect(markdownToSafeHtml('Reutlingen\\\nHallo')).toBe('<p>Reutlingen<br>Hallo</p>');
    expect(markdownToSafeHtml('`a\\*b`')).toBe('<p><code>a\\*b</code></p>');
  });

  describe('tables', () => {
    const table = '| Antrag | Status | Betrag |\n|---|:---:|---:|\n| A-1 | offen | 12,00 |';

    it('renders a GFM pipe table with alignment inside a scroll wrapper', () => {
      const html = markdownToSafeHtml(table);
      expect(html.startsWith('<div class="mdv__table"><table><thead><tr><th>Antrag</th>')).toBe(true);
      expect(html).toContain('<th class="mdv__al--center">Status</th>');
      expect(html).toContain('<td class="mdv__al--right">12,00</td>');
      expect(html).toContain('<td>A-1</td>');
    });

    it('renders left alignment, short rows and rows without outer pipes', () => {
      const html = markdownToSafeHtml('a | b\n:-- | ---\n1 |\nnach');
      expect(html).toContain('<th class="mdv__al--left">a</th>');
      expect(html).toContain('<tr><td class="mdv__al--left">1</td><td></td></tr>');
      expect(html).toContain('<p>nach</p>');
    });

    it('keeps an escaped pipe inside its cell', () => {
      expect(markdownToSafeHtml('| a |\n| --- |\n| x \\| y |')).toContain('<td>x | y</td>');
    });

    it('escapes HTML in cells', () => {
      const html = markdownToSafeHtml('| a |\n| --- |\n| <script>alert(1)</script> |');
      expect(html).not.toContain('<script>');
      expect(html).toContain('<td>&lt;script&gt;alert(1)&lt;/script&gt;</td>');
    });

    it('needs a separator row with the column count of the header', () => {
      expect(markdownToSafeHtml('| a | b |\n| --- |')).not.toContain('<table>');
      expect(markdownToSafeHtml('a | b\nkein Trenner')).toBe('<p>a | b<br>kein Trenner</p>');
      expect(markdownToSafeHtml('a | b\n| x | -- |')).not.toContain('<table>');
      expect(markdownToSafeHtml('a | b\n---')).toBe('<p>a | b</p>\n<hr>');
      expect(markdownToSafeHtml('a | b\nfoo-bar')).not.toContain('<table>');
    });
  });

  describe('images', () => {
    const id = '0b8f3c3e-4d6a-4f43-9a1e-2f0c1d2e3f40';

    it('renders the canonical path as a lazy image', () => {
      expect(markdownToSafeHtml(`![Plan](/api/media/images/${id})`)).toBe(
        `<p><img src="/api/media/images/${id}" alt="Plan" loading="lazy" decoding="async"></p>`,
      );
    });

    it('maps the source through imageSrc', () => {
      const html = markdownToSafeHtml(`![x](/api/media/images/${id})`, {
        imageSrc: (i) => `/api/public/protocols/p"1/images/${i}`,
      });
      expect(html).toContain(`src="/api/public/protocols/p&quot;1/images/${id}"`);
    });

    it('renders the alt text only when imageSrc is null', () => {
      expect(markdownToSafeHtml(`![Plan](/api/media/images/${id})`, { imageSrc: null })).toBe(
        '<p>Plan</p>',
      );
      expect(markdownToSafeHtml(`a ![](/api/media/images/${id}) b`, { imageSrc: null })).toBe(
        '<p>a  b</p>',
      );
    });

    it.each([
      ['javascript', '![x](javascript:alert(1))'],
      ['external', '![x](https://evil/p.png)'],
      ['traversal', '![x](/api/media/images/../../x)'],
      ['upper case uuid', `![x](/api/media/images/${id.toUpperCase()})`],
      ['data', '![x](data:image/png;base64,AAAA)'],
    ])('never loads a %s image', (_kind, src) => {
      const html = markdownToSafeHtml(src);
      expect(html).not.toContain('<img');
      expect(html).not.toContain('<a ');
      expect(html).toContain('x');
    });

    it('escapes quotes and markup in the alt text', () => {
      const html = markdownToSafeHtml(`![a" onerror="x' **b**](/api/media/images/${id})`);
      expect(html).toContain('alt="a&quot; onerror=&quot;x&#39; **b**"');
      expect(html).not.toContain('<strong>');
    });
  });

  it('renders horizontal rules, strike-through and task items', () => {
    expect(markdownToSafeHtml('---')).toBe('<hr>');
    expect(markdownToSafeHtml('* * *')).toBe('<hr>');
    expect(markdownToSafeHtml('~~alt~~ neu')).toBe('<p><del>alt</del> neu</p>');
    expect(markdownToSafeHtml('- [ ] offen\n- [x] fertig')).toBe(
      '<ul><li class="mdv__task"><input type="checkbox" disabled> offen</li>' +
        '<li class="mdv__task"><input type="checkbox" disabled checked> fertig</li></ul>',
    );
  });

  it('renders callouts and keeps an unknown marker as a quote', () => {
    const html = markdownToSafeHtml('> [!abstimmung] **Frage**\n> ja: 3');
    expect(html).toBe(
      '<div class="callout callout--abstimmung"><p class="callout__title">Abstimmung</p>' +
        '<p><strong>Frage</strong><br>ja: 3</p></div>',
    );
    expect(markdownToSafeHtml('> [!NOTE]')).toContain('callout--note');
    expect(markdownToSafeHtml('> [!FOO] bar')).toBe('<blockquote><p>[!FOO] bar</p></blockquote>');
  });

  it('renders an embedded PDF as a file badge, or as its name without badges (spec github.com/STUPA-MAKERS/ui-kit:000863)', () => {
    const id = '0b8f3c3e-4d6a-4f43-9a1e-2f0c1d2e3f40';
    const src = `Siehe [Angebot \\[neu\\].pdf](/api/media/documents/${id}).`;
    const docs = {
      pages: { [id]: 3 },
      pagesText: (n: number) => `${n} Seiten`,
      label: (name: string) => `PDF öffnen: ${name}`,
    };
    const html = markdownToSafeHtml(src, { documents: docs });
    expect(html).toContain(`<button type="button" class="mdv__doc" data-doc="${id}" aria-label="PDF öffnen: Angebot [neu].pdf">`);
    expect(html).toContain('<span class="mdv__doc-name">Angebot [neu].pdf</span>');
    expect(html).toContain('<span class="mdv__doc-pages">3 Seiten</span>');
    expect(markdownToSafeHtml(src)).toBe('<p>Siehe Angebot [neu].pdf.</p>');
    expect(markdownToSafeHtml(`[x](/api/media/documents/${id}/x)`, { documents: docs })).not.toContain('mdv__doc');
    expect(documentIdsIn(`[a](/api/media/documents/${id}) [b](/api/media/documents/${id})`)).toEqual([id]);
  });

  it('renders a time note as one line with its time (spec 000872)', () => {
    expect(markdownToSafeHtml('> [!anmerkung 8:05] **Anna** geht')).toBe(
      '<p class="mdv__time-note">08:05 Uhr · <strong>Anna</strong> geht</p>',
    );
    expect(markdownToSafeHtml('> [!anmerkung 18:42]')).toBe('<p class="mdv__time-note">18:42 Uhr</p>');
    expect(markdownToSafeHtml('> [!anmerkung 25:00] x')).toBe('<blockquote><p>[!anmerkung 25:00] x</p></blockquote>');
    expect(markdownToSafeHtml('> [!anmerkung 9:00] a\n> b')).toBe(
      '<p class="mdv__time-note">09:00 Uhr · a</p><blockquote><p>b</p></blockquote>',
    );
  });

  it('honours headingOffset', () => {
    expect(markdownToSafeHtml('# Titel', { headingOffset: 0 })).toBe('<h1>Titel</h1>');
    expect(markdownToSafeHtml('###### Tief', { headingOffset: 3 })).toBe('<h6>Tief</h6>');
  });

  it('renders app paths as links but no protocol-relative URL', () => {
    expect(markdownToSafeHtml('[A](/applications/1)')).toContain('<a href="/applications/1"');
    expect(markdownToSafeHtml('[A](//evil.test)')).not.toContain('<a ');
    const quoted = markdownToSafeHtml('[A](https://e.test/"x)');
    expect(quoted).toContain('[A](');
    expect(quoted).not.toMatch(/href="[^"]*&quot;/);
  });

  describe('links', () => {
    it('renders app paths and anchors in the same tab', () => {
      expect(markdownToSafeHtml('[Antrag](/applications/1?tab=a&b=2)')).toBe(
        '<p><a href="/applications/1?tab=a&amp;b=2">Antrag</a></p>',
      );
      expect(markdownToSafeHtml('[oben](#top)')).toBe('<p><a href="#top">oben</a></p>');
    });

    it('opens http, https and mailto links in a new tab', () => {
      expect(markdownToSafeHtml('[M](mailto:a@b.de)')).toContain(
        '<a href="mailto:a@b.de" target="_blank" rel="noopener noreferrer">M</a>',
      );
      expect(markdownToSafeHtml('[H](http://x.de)')).toContain('target="_blank"');
    });

    it('keeps balanced parentheses in the destination', () => {
      expect(markdownToSafeHtml('[W](https://de.wikipedia.org/wiki/A_(B)) danach')).toBe(
        '<p><a href="https://de.wikipedia.org/wiki/A_(B)" target="_blank" rel="noopener noreferrer">W</a> danach</p>',
      );
    });

    it.each([
      ['javascript', '[x](javascript:alert(1))'],
      ['data', '[x](data:text/html,1)'],
      ['vbscript', '[x](vbscript:msgbox)'],
      ['backslash', '[x](/\\evil.test)'],
      ['protocol-relative', '[x](//evil.test)'],
      ['relative', '[x](foo/bar)'],
      ['empty label', '[](/a)'],
      ['space', '[x](/a b)'],
      ['unclosed', '[x](/a'],
      ['no paren', '[x] /a'],
    ])('keeps a %s link as text', (_kind, src) => {
      const html = markdownToSafeHtml(src);
      expect(html).not.toContain('<a ');
      expect(html).toContain('[');
    });

    it('links only the inner part of a nested label', () => {
      expect(markdownToSafeHtml('[a [b](/c)')).toBe('<p>[a <a href="/c">b</a></p>');
    });

    it('renders a link inside a table cell', () => {
      const html = markdownToSafeHtml('| A |\n| --- |\n| [T-1](/tickets/1) |');
      expect(html).toContain('<td><a href="/tickets/1">T-1</a></td>');
    });

    it('autolinks bare URLs, but not inside code or links', () => {
      expect(markdownToSafeHtml('Siehe https://x.de/a.')).toBe(
        '<p>Siehe <a href="https://x.de/a" target="_blank" rel="noopener noreferrer">https://x.de/a</a>.</p>',
      );
      expect(markdownToSafeHtml('`https://x.de`')).toBe('<p><code>https://x.de</code></p>');
      expect(markdownToSafeHtml('[https://x.de](https://y.de)')).toBe(
        '<p><a href="https://y.de" target="_blank" rel="noopener noreferrer">https://x.de</a></p>',
      );
    });

    it('wraps an image in a link', () => {
      const id = '0b8f3c3e-4d6a-4f43-9a1e-2f0c1d2e3f40';
      expect(markdownToSafeHtml(`[![P](/api/media/images/${id})](/x)`)).toContain(
        `<a href="/x"><img src="/api/media/images/${id}"`,
      );
    });
  });

  it('keeps code spans inside a link label and emphasis out of attributes', () => {
    expect(markdownToSafeHtml('[`x` **y**](https://e.test/a_b_c)')).toBe(
      '<p><a href="https://e.test/a_b_c" target="_blank" rel="noopener noreferrer">' +
        '<code>x</code> <strong>y</strong></a></p>',
    );
  });

  describe('placeholder injection', () => {
    const id = '0b8f3c3e-4d6a-4f43-9a1e-2f0c1d2e3f40';

    it('strips control characters, so a forged placeholder cannot break an attribute', () => {
      const html = markdownToSafeHtml(
        `![\u00001\u0000](/api/media/images/${id}) [x](https://a/onerror=alert(1)//)`,
      );
      // eslint-disable-next-line no-control-regex -- the NUL sentinel must not survive
      expect(html).not.toMatch(/[\u0000-\u001f]/);
      expect(html).toContain(`<img src="/api/media/images/${id}" alt="1" loading="lazy"`);
      expect(html).toContain('<a href="https://a/onerror=alert(1)//" target="_blank"');
      const doc = new DOMParser().parseFromString(html, 'text/html');
      const img = doc.querySelector('img');
      expect(img?.getAttributeNames().sort()).toEqual(['alt', 'decoding', 'loading', 'src']);
      expect(doc.querySelectorAll('[onerror]').length).toBe(0);
    });

    it('terminates on a self-referencing placeholder', () => {
      expect(markdownToSafeHtml(`![\u00000\u0000](/api/media/images/${id})`)).toBe(
        `<p><img src="/api/media/images/${id}" alt="0" loading="lazy" decoding="async"></p>`,
      );
      expect(markdownToSafeHtml('`a\u00000\u0000` b\u0007c')).toBe('<p><code>a0</code> bc</p>');
    });

    it('keeps tabs and line breaks', () => {
      expect(markdownToSafeHtml('a\tb\r\nc')).toBe('<p>a\tb<br>c</p>');
    });

    it('puts the plain text of a code span into the alt text', () => {
      expect(markdownToSafeHtml(`![\`a\` b](/api/media/images/${id})`)).toContain('alt="a b"');
    });
  });

  it('closes an unterminated fence at the end', () => {
    expect(markdownToSafeHtml('```\na')).toBe('<pre><code>a</code></pre>');
  });
});

describe('blackout marks', () => {
  const blackout = { mark: 'Wird öffentlich geschwärzt', bar: 'geschwärzt' };

  it('shows a marked name with the outline class and the tooltip (spec github.com/STUPA-MAKERS/ui-kit:000689)', () => {
    const html = markdownToSafeHtml('Es spricht %%Lena Hoffmann%%.', { blackout });
    expect(html).toContain('<span class="md-blackout" title="Wird öffentlich geschwärzt">Lena Hoffmann</span>');
  });

  it('draws the empty marker as a bar with a text for a screen reader (spec 000687)', () => {
    const html = markdownToSafeHtml('Es spricht %%%% und %%%%.', { blackout });
    expect(html.match(/<span class="md-bar" role="img" aria-label="geschwärzt"><\/span>/g)).toHaveLength(2);
    expect(html).not.toContain('%%');
  });

  it('keeps an escaped marker and escapes the marked text', () => {
    expect(markdownToSafeHtml('50 \\%% Rabatt', { blackout })).toContain('50 %% Rabatt');
    expect(markdownToSafeHtml('%%<b>x</b>%%', { blackout })).toContain('&lt;b&gt;x&lt;/b&gt;');
  });
});

describe('hasOpenBlackout (spec 000686)', () => {
  it.each([
    ['%%Lena', true],
    ['%%Lena%% und %%Rest', true],
    ['%%Lena%%', false],
    ['%%%%', false],
    ['50 \\%% Rabatt', false],
    ['', false],
  ])('%s gives %s', (text, open) => {
    expect(hasOpenBlackout(text)).toBe(open);
  });
});


describe('blackout blocks (spec 000965, 000967)', () => {
  const blackout = { mark: 'Wird öffentlich geschwärzt', bar: 'geschwärzt', block: 'Abschnitt geschwärzt' };
  const doc = '[Brief.pdf](/api/media/documents/0b9d1d3e-7a39-4b3f-9a4e-3c1f2a5b6c7d)';

  it('renders the blocks of a block in one box with the mark', () => {
    const html = markdownToSafeHtml(`Vorher.\n%%\nErster Absatz\n\n- Punkt\n\n${doc}\n%%\nDanach.`, { blackout });
    expect(html).toContain('<div class="md-blackout-block" title="Wird öffentlich geschwärzt">');
    expect(html).toContain('<p>Erster Absatz</p>');
    expect(html).toContain('<li>Punkt</li>');
    expect(html).toContain('<p>Vorher.</p>');
    expect(html).toContain('<p>Danach.</p>');
    expect(html).not.toContain('%%');
  });

  it('renders the empty block as the bar of a block', () => {
    const html = markdownToSafeHtml('Vorher.\n%%\n%%\nDanach.', { blackout });
    expect(html).toContain('<div class="md-bar-block" role="img" aria-label="Abschnitt geschwärzt"></div>');
  });

  it.each([
    ['Text\n%%\nGeheim', true],
    ['%%\nGeheim\n%%', false],
    ['%%\nA %%B%%\n%%', false],
    ['%%\nA\n%%\n%%\nB', true],
  ])('hasOpenBlackout(%j) gives %s', (text, open) => {
    expect(hasOpenBlackout(text)).toBe(open);
  });
});

describe('blackout blocks, edge cases (spec 000686, 000967)', () => {
  it('renders an open block as text', () => {
    const html = markdownToSafeHtml('Vorher.\n%%\nOffen', { blackout: { mark: 'm', bar: 'b' } });
    expect(html).toContain('<p>%%</p>');
    expect(html).toContain('<p>Offen</p>');
    expect(html).not.toContain('md-blackout-block');
  });

  it('labels the bar of a block with the bar text when no block text is given', () => {
    const html = markdownToSafeHtml('%%\n%%', { blackout: { mark: 'm', bar: 'geschwärzt' } });
    expect(html).toContain('aria-label="geschwärzt"');
  });

  it('renders a block without blackout texts', () => {
    expect(markdownToSafeHtml('%%\nText\n%%')).toContain('<div class="md-blackout-block" title="">');
  });
});
