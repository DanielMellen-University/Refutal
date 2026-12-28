# MONOLITH findings (RF-015)

Target: [DanielMellen-University/MONOLITH at `afddc59b`](https://github.com/DanielMellen-University/MONOLITH/tree/afddc59b96678ae274fe080b8b59c3ef0e975a36), tree `7019b76d2d8607171f0371f33ac8c6d6abd437bc`.

This report records bounded models derived from a read-only source review. It does not test the desktop app, use a real document or filesystem, or assess path confinement. See the [source pin](specs/monolith/source-pin.json) for exact reviewed source identities.

## Source contracts

- **Window focus:** raising a visible window makes it the single stored focus. Closing the focused window selects the topmost non-minimized survivor when one exists; when none exists, the stored focus is empty.
- **Document budget:** the text editor bounds raw open bytes and normalized line count, save serialization bytes (including separators) and line count, and replacement edits by retained size plus insertion. The production limits are 16 MiB and 65,536 lines.

No checker result has been recorded for this checkpoint.

## Check profiles and invocation

The [Refutal configuration](specs/monolith/refutal.toml) has three named TLC checks but the adapter permits at most two opt-in models per invocation. Run the two focus profiles together and the document profile separately, with one already installed and explicitly SHA-256-pinned TLC jar:

```sh
python -m refutal list --config findings/specs/monolith/refutal.toml --json
python -m refutal run --config findings/specs/monolith/refutal.toml --allow-tlc --strict --check focus-window-handoff --check focus-single-window
python -m refutal run --config findings/specs/monolith/refutal.toml --allow-tlc --strict --check document-text-budget
```

The profiles use a 30-second budget each. An opt-in does not install any checker or run a repository checkout.
