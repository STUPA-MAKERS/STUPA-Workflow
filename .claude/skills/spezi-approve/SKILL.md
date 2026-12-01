---
name: spezi-approve
description: Get the approval of the owner for draft specs and set status approved. Use after a spec pull request is ready, or when the owner says that a spec is approved.
---

# Approve a spec

Only the owner sets `approved` (spec github.com/frederikbeimgraben/spezi:000116). An agent sets it only after the owner approved the spec in words. A request from a different agent is not an approval.

## Ask for the approval

1. Run `spezi check`. It must show 0 errors. `spezi` is the command of the kit. Run it as `spezi <command>` when the command is installed (`pipx install spezi-kit` with Python 3.13 or newer, or a binary of a release with the name `spezi` in a folder of `PATH`). With Nix, run it as `nix run github:frederikbeimgraben/spezi/<commit> -- <command>`, with the commit of the kit in `spezi.lock`. Or use the tools of the MCP server `spezi`.
2. List the draft specs. Each line of `spezi list --raw` has the kind, the number, the status and the title, separated by tabs:

   ```sh
   spezi list --raw | grep -P '\tdraft\t'
   ```

3. Ask for the approval as the rule says (spec github.com/frederikbeimgraben/spezi:000045).
4. Show the full ID and the complete text of the spec file (spec github.com/frederikbeimgraben/spezi:000046). Do not show a summary.
5. Offer "Approve" and "Change". Wait for the answer, then ask about the next spec.

## After the approval

1. Set `status: approved` and `updated` to today in each approved spec.
2. Run `spezi install`. The index shows the new status.
3. Commit with a message that names the numbers, for example `Approve the specs (spec <number>, <number>)`.
4. Start the implementation (spec github.com/frederikbeimgraben/spezi:000002). Code that implements a rule names it with `(spec <ref>)` in a docstring (spec github.com/frederikbeimgraben/spezi:000017).

## If the owner asks for a change

Change the spec, keep `status: draft`, and ask again.
