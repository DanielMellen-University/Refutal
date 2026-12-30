# MONOLITH findings (RF-015)

Target: [DanielMellen-University/MONOLITH at `afddc59b`](https://github.com/DanielMellen-University/MONOLITH/tree/afddc59b96678ae274fe080b8b59c3ef0e975a36), tree `7019b76d2d8607171f0371f33ac8c6d6abd437bc`.

This report records bounded models derived from a read-only source review. It does not test the desktop app, use a real document or filesystem, or assess path confinement. See the [source pin](specs/monolith/source-pin.json) for exact reviewed source identities.

## Source contracts

- **Window focus:** raising a visible window makes it the single stored focus. Closing the focused window selects the topmost non-minimized survivor when one exists; when none exists, the stored focus is empty.
- **Document budget:** the text editor bounds raw open bytes and normalized line count, save serialization bytes (including separators) and line count, and replacement edits by retained size plus insertion. The production limits are 16 MiB and 65,536 lines.

The configured Refutal adapter returned **not run** for all three checks because no trusted TLC jar and SHA-256 pin were configured. No formal proof or counterexample was produced.

## Check profiles and invocation

The [Refutal configuration](specs/monolith/refutal.toml) has three named TLC checks but the adapter permits at most two opt-in models per invocation. Run the two focus profiles together and the document profile separately, with one already installed and explicitly SHA-256-pinned TLC jar:

```sh
python -m refutal list --config findings/specs/monolith/refutal.toml --json
python -m refutal run --config findings/specs/monolith/refutal.toml --allow-tlc --strict --check focus-window-handoff --check focus-single-window
python -m refutal run --config findings/specs/monolith/refutal.toml --allow-tlc --strict --check document-text-budget
```

The profiles use a 30-second budget each. An opt-in does not install any checker or run a repository checkout.

## Findings and limits

| Check | Bounds | Formal result |
| --- | --- | --- |
| `focus-window-handoff` | Three distinct window IDs, one focus slot, finite create/raise/minimize/close state machine | **Not run:** no configured trusted TLC jar |
| `focus-single-window` | One window ID; explicit empty, focused and minimized lifecycle | **Not run:** no configured trusted TLC jar |
| `document-text-budget` | 405 numeric guard probes over real caps and thresholds immediately below/at/above both limits | **Not run:** no configured trusted TLC jar |

The [preflight evidence](specs/monolith/preflight.json) retains the normalized result of each real adapter invocation with the exact config digest. Refutal 0.1.0 and Python 3.12.16 produced the JSON. OpenJDK 21.0.13.1 was installed, but no checker program reported a version because no TLC process started. CBMC was not on PATH, and this Refutal revision accepts configured CBMC models only for Relic and Wiretap C targets, not MONOLITH C++. No allowlist or target identity was changed.

### Corroboration, not a formal result

- The separate Python focus mirror exercised 3 reachable states and 6 operation edges with one window ID, and 55 states and 366 operation edges with three window IDs. These counts describe the mirror, not a TLC run. The suite checks unique active identity, live/visible topmost handoff, closing an inactive window without moving the active focus, all-hidden and empty survivors, and explicit restore.
- The arithmetic mirror checked all 405 guard probes against a mathematical-sum reference. The standalone [C fixture](specs/monolith/document_limits_fixture.c) additionally passed 23 assertions with GCC 14.2.0, including exact caps, invalid removals, and representative `size_t` extremes. It uses no application code or actual files. The CI-discovered Python suite verifies provenance, model configuration and LF-sensitive pins, portable mirrors and the recorded result. It does not require a checker or compiler.

```sh
python -m unittest discover -s tests -p test_monolith_findings.py -v
cc -std=c11 -Wall -Wextra -Werror findings/specs/monolith/document_limits_fixture.c -o /tmp/monolith-document-limits
/tmp/monolith-document-limits
```

### Mapping back to MONOLITH

- [Window raise and visible fallback](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/window/detail/wm_body_05.inc#L331-L425), [close cleanup and handoff](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/window/detail/wm_body_06.inc#L238-L306) and [taskbar minimize/restore](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/window/detail/wm_body_01b.inc#L68-L77) motivate the focus model. It represents quiescent single-threaded transitions, not callback reentrancy, close vetoes, host focus/menu suspension, SDL, or raw pointer lifetime.
- [Document limits and serialization](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/app/TextEditorApp.cpp#L437-L448), [open streaming limits](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/app/TextEditorApp.cpp#L543-L607), [save admission](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/app/TextEditorApp.cpp#L640-L656), and [edit budget](https://github.com/DanielMellen-University/MONOLITH/blob/afddc59b96678ae274fe080b8b59c3ef0e975a36/src/app/TextEditorApp.cpp#L1309-L1327) motivate the arithmetic. Newline parser and CRLF normalization are abstracted to normalized separator counts; save probes use two representative payload sums. The model does not exercise file stamps, interrupted writes, byte decoding, UI, or integration with the app.

No target bug was observed by these bounded fixture checks. That is not a claim that the target implementation is proved or bug-free. The pinned target was only inspected; no target changes or runtime were used.

Part of the [findings overview](README.md) across all five targets.
