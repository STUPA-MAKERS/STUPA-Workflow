---
id: "003216"
title: The services of the compose stack and their start order
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: component
implementation:
  - .
  - backend
  - deploy/docker-compose.yml
  - typst
scope:
  - deploy/docker-compose.yml
---

# The services of the compose stack and their start order

The services of `deploy/docker-compose.yml`, their images or build folders, their networks and their `depends_on` must agree with this diagram. The diagram must not show an environment value, a secret or a port of the host.

## Diagram

```mermaid
flowchart TD
  altcha["altcha"]
  api["api"]
  clamav["clamav"]
  migrate["migrate"]
  minio["minio"]
  postgres["postgres"]
  redis["redis"]
  typst["typst"]
  web["web"]
  worker["worker"]
  api -->|waits for| migrate
  api -->|waits for| minio
  api -->|waits for| postgres
  api -->|waits for| redis
  migrate -->|waits for| postgres
  web -->|waits for| api
  worker -->|waits for| clamav
  worker -->|waits for| migrate
  worker -->|waits for| minio
  worker -->|waits for| postgres
  worker -->|waits for| redis
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `altcha` | deploy/docker-compose.yml | The service of the image `ghcr.io/altcha-org/sentinel:1.31.1`, on the network internal. |
| `api` | backend | The service built from `backend`, on the networks internal, typst_net. |
| `clamav` | deploy/docker-compose.yml | The service of the image `clamav/clamav:1.4.3`, on the network internal. |
| `migrate` | backend | The service built from `backend`, on the network internal. |
| `minio` | deploy/docker-compose.yml | The service of the image `pgsty/minio:RELEASE.2026-08-04T00-00-00Z`, on the network internal. |
| `postgres` | deploy/docker-compose.yml | The service of the image `postgres:16-alpine`, on the network internal. |
| `redis` | deploy/docker-compose.yml | The service of the image `redis:7-alpine`, on the network internal. |
| `typst` | typst | The service built from `typst`, on the network typst_net. |
| `web` | . | The service built from `.`, on the networks internal, proxy. |
| `worker` | backend | The service built from `backend`, on the networks internal, typst_net. |

Reason: The diagram shows what starts before what and which service can reach which other service.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
