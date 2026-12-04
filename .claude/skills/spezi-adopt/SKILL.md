---
name: spezi-adopt
description: Add the spec format of frederikbeimgraben/spezi to a new or an existing project, or update a project to a newer version of the kit. Use when a project has no specs/ folder yet, or has its own spec format.
---

# Add the spec format to a project

`spezi` is the command of the kit. There are three ways to run it:

- With Nix: `nix run github:frederikbeimgraben/spezi/<commit> -- <command>`, with the commit of the kit in `spezi.lock`.
- With pip: Python 3.13 or newer. `pipx install spezi-kit`, or `pip install spezi-kit` in a virtual environment, then `spezi <command>`.
- With a binary: load `spezi-linux-x86_64`, `spezi-linux-arm64` or `spezi-windows-x86_64.exe` from <https://github.com/frederikbeimgraben/spezi/releases>. Rename it to `spezi` (`spezi.exe` on Windows), make it executable with `chmod +x spezi` and put it in a folder of `PATH`. Then run `spezi <command>`.

## New project, or a project without `specs/`

1. Run `spezi init` in the project root. With Nix:

   ```sh
   nix run github:frederikbeimgraben/spezi -- init
   ```

   `init` asks for the settings and writes `spezi.toml` and `spezi.lock`. It makes `specs/` and puts the rules of the kit in `specs/.upstream/github.com/frederikbeimgraben/spezi/` as an unchanged copy (spec github.com/frederikbeimgraben/spezi:000048). It copies the templates to `specs/.templates/` and the skills to `.claude/skills/`. It writes the CI file (`.github/workflows/spezi.yml`, `.gitlab/ci/spezi.yml`, included from `.gitlab-ci.yml`, or `.forgejo/workflows/spezi.yml`), the MCP server `spezi` in `.mcp.json`, the block with the rules for agents in `AGENTS.md` and the import in `CLAUDE.md`. It finds the forge in `git remote origin`. Give `--forge github`, `--forge gitlab` or `--forge codeberg` if it cannot. `-y` takes each proposal without a question.

2. To change a setting later, run `spezi configure`.
3. Commit and open a pull request.
4. The project numbers its own rules from `000001`. A reference to a kit rule has the form `github.com/frederikbeimgraben/spezi:<number>` (spec github.com/frederikbeimgraben/spezi:000047).

## Project with its own `specs/`

1. Move the files in `specs/` that are not rules out of `specs/` (spec github.com/frederikbeimgraben/spezi:000051). Also move an own `specs/README.md`: `spezi init` writes the index of the rules to this file.
2. Run `spezi init`. It keeps each other file of the kit that exists. It stops if `spezi.toml` exists.
3. Compare the rules of the project with the kit rules in `specs/.upstream/`. If a project rule contradicts a kit rule, ask the owner which one applies. Replace the kit rule with `replaces`, or change the project rule (spec github.com/frederikbeimgraben/spezi:000050).
4. Move the project specs to the kind folders (spec github.com/frederikbeimgraben/spezi:000004). A moved rule keeps its number (spec github.com/frederikbeimgraben/spezi:000014).

## Project with its own format outside `specs/`

For example, requirements in `docs/requirements/REQ-001-login.md`:

1. Run `spezi init` as for a new project.
2. For each old requirement, make one spec with `spezi new` (spec github.com/frederikbeimgraben/spezi:000110). A requirement with two rules becomes two specs (spec github.com/frederikbeimgraben/spezi:000019). The new number replaces the old ID. Ask the owner who is the `owner` of each spec.
3. Replace each reference to an old ID, for example `See REQ-001`, with `(spec <number>)` (spec github.com/frederikbeimgraben/spezi:000017). Keep a list of the old IDs and their numbers until each reference is changed.
4. Remove the old files when the owner approved the new specs.
5. Change the old text in `AGENTS.md` and `CLAUDE.md` that names the old format. Do not change the block that `spezi install` writes.
6. Run `spezi check`. A six-digit number in a Markdown file that names a rule and that is not in `(spec ...)` gives a warning (spec github.com/frederikbeimgraben/spezi:000130). Put the number in `(spec ...)`, or change the text when the number is no rule.

## Update the kit

1. Run `spezi update kit`. It resolves the `ref` of the kit in `spezi.toml` again. To change the version, run `spezi update kit <ref>`. It replaces the copy, the templates, the skills, the CI file and the MCP server entry, and writes the new commit to `spezi.lock` (spec github.com/frederikbeimgraben/spezi:000048, github.com/frederikbeimgraben/spezi:000082).
   `spezi update` without arguments does this for each repository of `spezi.toml`.
2. Read the diff of the copy. Replace a new rule that must not apply with `replaces` (spec github.com/frederikbeimgraben/spezi:000049), and fix each error. Open a pull request.

The rules of a different repository: `spezi add <repo> [<ref>]` adds a copy, and `spezi update <repo> [<ref>]` replaces it. `spezi add` without `<repo>` offers the known repositories. After a clone, or when a file of the kit is missing, run `spezi install`. It changes no version. `<repo>` is the full path, with each GitLab subgroup.
To take only some rules, add `--include <folder>` once for each folder below `specs/`, for example `--include style/python/`.
