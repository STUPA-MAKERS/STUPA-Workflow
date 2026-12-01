---
name: spezi-check
description: Check the specs in specs/ and the code against them. Run the checker, fix errors, and review what the checker cannot see. Use before a pull request, in a review, or when code and a spec may not agree.
---

# Check the specs

## Run the checker

`spezi` is the command of the kit. Run it as `spezi <command>` when the command is installed (`pipx install spezi-kit` with Python 3.13 or newer, or a binary of a release with the name `spezi` in a folder of `PATH`). With Nix, run it as `nix run github:frederikbeimgraben/spezi/<commit> -- <command>`, with the commit of the kit in `spezi.lock`. Or use the tools of the MCP server `spezi`.

```sh
spezi check          # check, exit 1 on an error
spezi install        # load the copies, write missing files, the index and AGENTS.md
```

Each error names the file and the rule number. Read that rule with `spezi show <number>` and fix the spec. Do not change a rule of the kit to make the check pass.

`spezi.toml` sets `repo`, `forge`, `base_ref`, `code_dirs`, `code_suffixes`, `max_elements`, `ste` and `own`, the switches in `[features]`, and `upstream` with `ref`, `include` and `transitive`.
Change a setting with `spezi configure`.

## Review what the checker cannot see

For each changed spec:

- One rule, one thing (spec github.com/frederikbeimgraben/spezi:000019). A test can decide (spec github.com/frederikbeimgraben/spezi:000020).
- ASD-STE100: active voice, short sentences, one word for one thing (spec github.com/frederikbeimgraben/spezi:000025).
- No history, no ticket, no pull request number (spec github.com/frederikbeimgraben/spezi:000024, github.com/frederikbeimgraben/spezi:000101).
- `Reason:` keeps the cause (spec github.com/frederikbeimgraben/spezi:000022).
- `implementation` and `tests` name the real code (spec github.com/frederikbeimgraben/spezi:000009, github.com/frederikbeimgraben/spezi:000023).
- A structure spec shows the code as it is (spec github.com/frederikbeimgraben/spezi:000195).

## Check the code against the specs

1. Find the rules of a file: search `scope` and `implementation` for its path, and `(spec ` in it.

   ```sh
   grep -rln "<path>" specs
   grep -rn "(spec " <path>
   ```

2. Read each rule. If the code and a rule do not agree, tell the owner (spec github.com/frederikbeimgraben/spezi:000202). Do not change the code or the spec silently.
3. A pull request with code names the approved spec that it implements (spec github.com/frederikbeimgraben/spezi:000002).
