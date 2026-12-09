---
name: be-paperless
description: The optional Paperless-ngx integration, only for links and the insert — one connection (address, address for links, token, the switch of the insert) at /admin/paperless behind admin.paperless, links between elements and Paperless documents, and the insert of a Paperless document into a protocol text, both behind paperless.use. The platform files nothing in Paperless and only reads. Covers PaperlessClient, ConnectionService, DocumentLinks, links_part_on, insert_on/links_on and PAPERLESS_HOST_ALLOWLIST. Use when working on backend/app/modules/paperless or the admin page pages/admin/paperless.
---

# Paperless — `backend/app/modules/paperless`

**Does:** Connects one Paperless-ngx instance for two things: links between an element and a Paperless document, and the insert of a Paperless document into a protocol text (spec 002511, 002512, 002513, 002514, 002515, 002522, 002524, 002527, 002528, 002529, 002531, 002534, 002762, 002844). The integration is optional: without an address and a token nothing runs. The platform only reads from Paperless: it uploads, tags and deletes nothing (spec 002522).

**Key files:**
- `paperless/models.py` — `PaperlessSettings` (single row `id = 1`: `base_url` (the API address the server calls), `public_url` (the optional "Adresse für Links"; every browser link uses `client.link_address(base_url, public_url)`, never `base_url` alone, (spec 002844)), `token`, `insert_enabled`) and `PaperlessDocument` (a linked document, see the links below).
- `paperless/client.py` — `PaperlessClient`: `check`, `search`, `document`, `title`, `download`. Every call is a `GET`. `PaperlessError(code)` with the codes `blocked`, `timeout`, `unreachable`, `redirect`, `unauthorized`, `status`, `format`. `address_allowed`, `normalize_url`, `link_address`, `document_url`.
- `paperless/connection.py` — `ConnectionService`: `row`, `read`, `save` (422 `paperless_host_not_allowed`, `token_required`, `paperless_link_address_invalid`; audit `paperless_connection`), `client`, `test`. `insert_on(row)` (switch `insert_enabled` and a connection) and `links_on(row)` (a connection: address and token; the links have no switch (spec 002762)). `get_connection_service` lives here, so `protocol` can depend on it.
- `paperless/links.py` — `DocumentLinks`, `links_part_on(session)`, `document_ref` / `document_number`, `connection_of`.
- `paperless/router.py` — the routes.

**API surface:**
- `GET/PUT /api/admin/paperless`, `POST /api/admin/paperless/test` — permission `admin.paperless`.
- `GET /api/paperless/insert` (`{enabled, linkEnabled}`) and `GET /api/paperless/search?q=` — permission `paperless.use`; an agent token is refused (spec 002921).
- `POST /api/meetings/{id}/documents/paperless` — the copy, a route of the protocol (`protocol/documents_router.py`).
- No MCP tool for the admin routes, the insert and the search: they are in the exclusion list of the MCP route parity test.

**Conventions & gotchas:**
- **The token is write-only** (spec 002515): no response model has it, no log line and no audit entry names it. `PUT` without `token` keeps the stored one; `clearToken` removes it. A new `baseUrl` needs the token again (spec 002813).
- **The host allowlist is checked twice** (spec 002514): at the save and in `PaperlessClient._send` before every call. `PAPERLESS_HOST_ALLOWLIST` empty allows no host. The client follows no redirect.
- The insert with the slash command `Paperless` (spec 002527, 002528, 002529, 002534) is on while `insert_on(row)` holds. The search (`PaperlessClient.search`: full text, 20 hits, 5 s limit; an empty query answers the newest documents) answers 404 while the insert is off and 503 `paperless_unavailable` for each `PaperlessError`. The copy needs the write right of the Sitzung and `paperless.use`: `PaperlessClient.title` + `download` (archive PDF, cap `markdown_document_max_bytes`), then `MediaService.upload_document(..., paperless_document_id=)` (scan and PDF check as for an upload), the column `markdown_document.paperless_document_id` and the audit action `PAPERLESS_INSERTED`. A test overrides `get_connection_service` to inject the fake client.
- The links to Paperless documents (spec 002763, 002764, 002765, 002766, 002768) live in `paperless/links.py` and in the link code of `todos` (be-todos). The link kind is `paperless`, the last of `LINK_KINDS`. The end of a link is a row of `paperless_document` (`document_id`, `title`, `document_type`, `created`, `stored_at`), and its id comes from the number of the document (`document_ref` / `document_number`), so the link search names a document before a row exists and each document has one row. `DocumentLinks.store` reads title, type and date from Paperless (`PaperlessClient.document`, a list read with `id__in`) at each new link; `DocumentLinks.stored` serves every read, without a call. The links are on while `links_part_on(session)` holds: feature `paperless` and a connection (`links_on(row)`). `connection_of` builds the connection service; a test puts a fake Paperless there. The unit tests stub `links_part_on` as off (`tests/unit/conftest.py`); the tests of the links are `tests/integration/modules/todos/test_paperless_links.py`. Rules: `paperless.use` for each read, add and remove (403 `link_forbidden`), no card grant, no link between two documents (422 `link_paperless_pair`, check `ck_link_one_paperless`), 503 `paperless_unavailable` for a new link or the search of the kind in an outage, and the header `X-Paperless-Unavailable: 1` on the search over all kinds. The graph leaves the kind out for a person without `paperless.use`.
- The audit actions `paperless_filed` and `paperless_connection` of old entries stay in the catalog, so the log still names them.
- Tests: `tests/_support/paperless_fakes.py` (`FakePaperless` behind `httpx.MockTransport`).

- Feature switch `paperless` under /admin/features (spec 002762) (on by default): off = the routes under `/api/paperless`, `/api/admin/paperless` and the copy route answer 404 `feature_disabled` (`app/feature_routes.py`; a new route outside these prefixes needs a line there), and the frontend hides the admin page and every entry (`PaperlessService.canUse()` reads `FeatureService.isOn('paperless')`). The connection stays.

**Frontend:** `pages/admin/paperless` (kit settings screen with no own styles: connection, token, the switch "Aus Paperless einfügen", the action "Verbindung testen"), `core/api/paperless.service.ts` (`insertOn`, `linksOn`, `search`).

**Related:** be-protocol, be-media, be-todos, be-graph, be-webhooks (same SSRF concern), deploy
