---
id: "003722"
title: A backup encrypts to a post-quantum age recipient
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - backend/app/modules/backup
  - backend/Dockerfile
  - deploy/
---

# A backup encrypts to a post-quantum age recipient

`BACKUP_AGE_RECIPIENT` can be a classic age recipient (`age1…`, X25519) or a post-quantum age recipient (`age1pq1…`, ML-KEM-768 with X25519). The platform must encrypt a new backup to the configured recipient. For a post-quantum recipient, it must stream the archive through the `age` command (version 1.3 or later). The image of the API and the worker must hold this command, pinned by its SHA-256. For a classic recipient, it must keep pyrage.

The identity file (`BACKUP_AGE_IDENTITY_FILE`) can hold classic and post-quantum identities, one per line. A restore must read the stanza of the archive. It must decrypt an archive with a post-quantum stanza through the `age` command, and an archive with an X25519 stanza through pyrage. Thus each older archive stays readable.

The guide of the deployment (`deploy/README.md`) must make a post-quantum key pair for a new installation. An installation with a classic recipient keeps working.

Reason: An attacker can copy an archive today and decrypt it when a quantum computer breaks X25519. The hybrid recipient prevents that. pyrage has no release with post-quantum recipients yet, so the `age` command does that work. The type of the stanza tells which path can read an archive, so no old archive needs a new encryption.

Test: A unit test encrypts a stream to a post-quantum recipient and decrypts it with the identity. A unit test decrypts an X25519 archive and a post-quantum archive with one identity file that holds both identities. A unit test with a wrong identity gets the error of spec 000301. A test of the image finds the `age` command with version 1.3 or later.
