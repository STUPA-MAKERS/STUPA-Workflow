---
id: "000683"
title: The stack spec shows the services of the compose stack
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - "backend/tests/unit/scripts/test_build_uml.py:test_stack_spec_has_each_service_and_no_digest"
implementation:
  - scripts/build_uml.py
  - specs/structures/deploy/stack
scope:
  - specs/
  - scripts/
  - deploy/docker-compose.yml
---

# The stack spec shows the services of the compose stack

The folder `specs/structures/deploy/stack/` must hold one spec that shows each service of `deploy/docker-compose.yml` as one node, with its image without the digest or the folder of its build, and its networks. It must show one edge for each entry of `depends_on`, from the service to the service that it waits for. The spec must not show an environment value, a secret or a port of the host.

Reason: The stack has a dozen services on two networks. The diagram shows what starts before what and which service can reach which other service.

Test: A unit test builds the spec from the compose file and finds each service.
