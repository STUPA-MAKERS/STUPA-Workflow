---
id: "003189"
title: The database models of the module auth
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/auth/models.py
  - backend/app/modules/auth/oauth_models.py
scope:
  - backend/app/modules/auth
---

# The database models of the module auth

The SQLAlchemy models of the module `auth` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class ApplicantSession {
    +sid: TEXT
    +application_id: CHAR NULL
    +email: CITEXT NULL
    +expires_at: DATETIME
    +revoked_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class AuthSession {
    +sid: TEXT
    +principal_id: CHAR
    +expires_at: DATETIME
    +refresh_token: TEXT NULL
    +id_token: TEXT NULL
    +client: TEXT in web, pwa
    +revalidated_at: DATETIME
    +id: CHAR PK
    +created_at: DATETIME
  }
  class EmailLoginLink {
    +email: CITEXT
    +token_hash: BLOB
    +expires_at: DATETIME
    +used_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class LoginSettings {
    +id: INTEGER PK
    +web_session_days: INTEGER
    +pwa_session_days: INTEGER
    +updated_at: DATETIME
    +updated_by: TEXT NULL
  }
  class OAuthAuthorizationCode {
    +code_hash: BLOB
    +principal_id: CHAR
    +client_id: TEXT
    +redirect_uri: TEXT
    +code_challenge: TEXT
    +scope: TEXT
    +access_ttl_seconds: INTEGER NULL
    +expires_at: DATETIME
    +used_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class OAuthToken {
    +principal_id: CHAR
    +client_id: TEXT
    +access_token_hash: BLOB
    +refresh_token_hash: BLOB NULL
    +scope: TEXT
    +access_ttl_seconds: INTEGER NULL
    +access_expires_at: DATETIME NULL
    +refresh_expires_at: DATETIME NULL
    +revoked_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class Principal {
    +sub: TEXT
    +email: CITEXT NULL
    +display_name: TEXT NULL
    +oidc_groups: JSONB NULL
    +last_login: DATETIME NULL
    +active: BOOLEAN
    +calendar_token: TEXT NULL
    +calendar_token_hash: TEXT NULL
    +merged_into: CHAR NULL
    +merged_at: DATETIME NULL
    +id: CHAR PK
  }
  class Application
  ApplicantSession "*" --> "1" Application : application_id, CASCADE
  AuthSession "*" --> "1" Principal : principal_id, CASCADE
  OAuthAuthorizationCode "*" --> "1" Principal : principal_id, CASCADE
  OAuthToken "*" --> "1" Principal : principal_id, CASCADE
  Principal "*" --> "1" Principal : merged_into, RESTRICT
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `ApplicantSession` | backend/app/modules/auth/models.py | Server session of a magic-link applicant. |
| `AuthSession` | backend/app/modules/auth/models.py | Server session of an OIDC principal. |
| `EmailLoginLink` | backend/app/modules/auth/models.py | Login link of the e-mail login for an address without an account. |
| `LoginSettings` | backend/app/modules/auth/models.py | Lifetimes of a principal session (single row id=1). |
| `OAuthAuthorizationCode` | backend/app/modules/auth/oauth_models.py | Short-lived, single-use authorization code, bound to a PKCE challenge. |
| `OAuthToken` | backend/app/modules/auth/oauth_models.py | Opaque, hashed access and refresh token pair. |
| `Principal` | backend/app/modules/auth/models.py | OIDC subject from the IdP. |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
