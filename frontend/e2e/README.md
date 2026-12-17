# E2E tests — Playwright against the real compose stack

End-to-end coverage of the core user journeys against the **real**
stack (FastAPI + Angular + Postgres + Redis + MinIO behind Nginx), **not**
against the mock API (the mock API is off). Magic-link mails land in the `mailpit` SMTP
sink.

## Run

```bash
scripts/e2e.sh
```

The script starts the stack under its own `COMPOSE_PROJECT_NAME=antrag-e2e`, so it
leaves other stacks alone. It writes a throwaway `deploy/.env` (mock OFF, mailpit
SMTP, ALTCHA and rate limit OFF for determinism), seeds deterministic fixtures, runs
Playwright and cleans up fully (`down -v`). Precondition: run
`npm ci && npx playwright install --with-deps chromium` once in `frontend/`.

## Covered — gating (blocking, every PR, CI job `e2e`)

Deterministic. No Keycloak, document service or ClamAV on the gate path:

- **01 apply** — the public apply wizard through ALL steps to the review summary
  (application type → "Angaben" with the dynamic form of the seeded form version and
  a draft upload of a PDF → contact → review). The final submit click is NOT
  part of the assertion. Test 02 covers the real application *creation* and the
  follow-up journey (scenario 1, part).
- **02 magic-link-flow** — create the application → magic link (real SMTP over
  mailpit) → edit → the admin moves it to `pruefung` with a flow transition →
  read-only and locked (scenarios 1 + 2 + read-only).
- **03 rbac** — an unauthenticated visitor does not see the guarded routes
  (scenario 7).
- **04 admin-form** — form builder: add a field → the form version **persists**
  (the success toast fires only on a 2xx from the server) (scenario 6).
- **05 budget-pots** — budget pots view plus pot creation.
- **06 axe** — every route of `axe-routes.ts`, in the light and the dark theme, through
  `@axe-core/playwright` with the WCAG 2.0/2.1/2.2 A and AA tags. A violation fails the
  test (spec github.com/STUPA-MAKERS/ui-kit:000491). The jest contract `src/app/axe-routes.contract.spec.ts` fails when a
  route of `app.routes.ts` is not in the table.

**The suite therefore covers 4 of the 7 SDS scenarios green and for real** (1 apply plus
magic link, 2 flow, 6 admin config, 7 RBAC) **plus** budget pots and read-only.

## Left out on purpose

Frederik's rule is "stable before flaky". A full green run of all 7 scenarios against
the real stack is not reliably deterministic in CI (WebSocket timing, PDF render,
Keycloak, ClamAV). These scenarios are not in the suite. Empty `test.fixme()` stubs
would only fake coverage.

- 3 async voting
- 4 live vote (WebSocket, 2 contexts + beamer)
- 5 protocol → PDF → send
- OIDC login over a Keycloak test realm

## Architecture notes

- **Seed** (`deploy/e2e/seed.py`, one-shot service `seed`): creates an **active form
  version and flow version** for the default application type `foerderantrag` that
  migration `0018` seeds. Without them `POST /applications` fails. The seed also mints
  an **admin server session** with the application's own `create_principal_session`,
  which knows `SESSION_SECRET`. That yields the `ap_session` cookie. This is no
  production backdoor: only the test seed calls the normal signing function, in the
  same way as `force_login` in Django. `global-setup.ts` builds the admin
  `storageState` from it.
- **CSRF**: the middleware enforces CSRF only when an auth cookie is present
  (middleware.py). The unauthenticated setup POSTs (apply, magic link) need no CSRF
  token. Authenticated writes go through the real Angular UI, whose interceptor
  mirrors the double-submit token.
- **OIDC and ALTCHA OFF**: the optional secrets must NOT be set to an empty string.
  `app.settings` demands `min_length=16`, so an empty value breaks `get_settings()`
  and migrate exits 1. `scripts/e2e.sh` strips the empty lines from the e2e `.env`.
- **Migration 0019** (`org.application.edit`): the flow transition endpoints and the
  frontend gating need the permission `org.application.edit`. Migration `0003` seeded it
  to NO role, the same seed gap as `org.admin.form.manage` and `org.admin.flow.manage` in 0010 and
  0016. Without it even an admin cannot move an application through the flow.
  `0019_seed_application_manage` adds it to the admin role, idempotent
  (down_revision = 0018, single head).
- **web healthcheck and mounts** (overlay): web uses `127.0.0.1` instead of
  `localhost`, because nginx listens on IPv4 only and the conf mount is read-only. The
  `:z` mounts serve SELinux and podman locally and are a no-op on CI docker.
