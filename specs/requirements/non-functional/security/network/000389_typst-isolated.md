---
id: "000389"
title: The render service has no network egress
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-06
implementation:
  - deploy/docker-compose.yml
scope:
  - deploy/
---

# The render service has no network egress

The typst service must run only on an internal network, with a read-only root file system, a tmpfs `/tmp` and no capabilities.
