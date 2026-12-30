# Bedrock: bounded WAL and MVCC findings

Reviewed Bedrock commit [`68ad13f013b13287445feeca0f646e5458863cee`](https://github.com/DanielMellen-University/Bedrock/tree/68ad13f013b13287445feeca0f646e5458863cee) on a cloud scratch computer. The checkout was read-only for this task: no source was changed, committed, pushed, or executed. All findings artifacts live in Refutal.

| Invariant | Adapter and bound | Result on this run |
| --- | --- | --- |
| **WAL recovery.** Redo committed page images in log order, undo unfinished or aborted writes in reverse order unless a newer committed write addresses the same page, and preserve images on a second recovery. | Kani 0.69.0, unwind 8, 90 seconds per harness; at most two ordered writes and two page IDs; any byte represents one complete page image. | **Not run:** matching preinstalled Linux Kani absent. |
| **MVCC page selection.** Read the first image replaced strictly after the snapshot, then an open write's saved image, then the file image; retaining only versions needed by active snapshots must preserve their reads. | Kani 0.69.0, unwind 8, 90 seconds per harness; one page, up to two historical images, one pending image and up to three active snapshot timestamps. Commit stamps 0–4 in the gap scenario; any byte represents one complete page image. | **Not run:** matching preinstalled Linux Kani absent. |

Refutal 0.1.0 on Python 3.12.16 parsed the configuration and attempted both check groups through its real CLI. Both returned `scope: not_run`. The built-in Bedrock repository adapter also reached preflight on the exact exported source, pin `e9a6a99efc0163a9061af13f8528a1ba534efe10dd03b1b99056ebc5ad62135f` (61 files, 965,491 bytes). It skipped without build/test stages because Cargo and rustc were absent. Git 2.56.1 verified the source pin's eight reviewed file objects. No checker was downloaded. There is no Bedrock counterexample, proof, or native test result from this run; a skip or command exit zero is not a pass.

## What the models do and do not cover

- [WAL model](specs/bedrock/wal.rs): the ordering and per-page supersession rule come from pinned [recovery analysis, redo, undo and recover](https://github.com/DanielMellen-University/Bedrock/blob/68ad13f013b13287445feeca0f646e5458863cee/src/recovery.rs#L83-L214), with record framing kept separate in [the WAL module](https://github.com/DanielMellen-University/Bedrock/blob/68ad13f013b13287445feeca0f646e5458863cee/src/wal.rs). This model starts after valid records have been classified and abstracts full pages as opaque values. It says nothing about WAL frame parsing, byte-level corruption, filesystem behavior or a physical crash.
- [MVCC model](specs/bedrock/mvcc.rs): selection and garbage collection come from [`Inner::image_for` and `Inner::collect`](https://github.com/DanielMellen-University/Bedrock/blob/68ad13f013b13287445feeca0f646e5458863cee/src/mvcc.rs#L81-L113), with pending-to-committed images in [`VersionStore::commit`, `replace_page`, and `read_page`](https://github.com/DanielMellen-University/Bedrock/blob/68ad13f013b13287445feeca0f646e5458863cee/src/mvcc.rs#L185-L235). It assumes retained images are ordered and the necessary before-images were saved. Bedrock uses this page-level machinery for rows, index entries and catalog pages, but the model does not execute SQL, traverse a tree, or test thread synchronization, crash behavior, or catalog changes.
- SQL writes and catalog changes go directly to the database file, not through the separate page-level WAL API. No SQL crash-safety claim is made. See Bedrock's [known limits](https://github.com/DanielMellen-University/Bedrock/blob/68ad13f013b13287445feeca0f646e5458863cee/README.md#L132-L138) and [concurrency notes](https://github.com/DanielMellen-University/Bedrock/blob/68ad13f013b13287445feeca0f646e5458863cee/docs/CONCURRENCY.md). No parser/log fuzzing or target modification was performed.

[Source provenance](specs/bedrock/target.json) lists the exact target tree and reviewed source objects. [Recorded evidence](specs/bedrock/run-evidence.json) keeps tool outcomes separate from the attempted commands.

## Reproduce the preflight or run the reviewed models

From the Refutal checkout, listing and the default check are safe without a solver; the third command requires explicit opt-in and only invokes a matching preinstalled Linux Kani:

```sh
python -m refutal list --config findings/specs/bedrock/refutal.toml --json
python -m refutal run --config findings/specs/bedrock/refutal.toml --strict --json
python -m refutal run --config findings/specs/bedrock/refutal.toml --allow-kani --strict --json
```

The Kani adapter hashes the standalone model file before execution. Even when a later run reports `proved`, it verifies the model's configured obligations within its bounds, not a compiled Bedrock crate. Inspect the JSON outcome, scope and reason; a timeout, missing dependency or inadequate bound is not evidence of correctness.

For the distinct native baseline, use an already-reviewed local export of the exact pinned Bedrock commit. `BEDROCK_EXPORT` below refers to that export. The adapter checks the fresh source pin, snapshots it to scratch and uses fixed offline Cargo commands if the Rust 1.87-or-newer toolchain is available:

```sh
python -m refutal repo plan bedrock --workspace "$BEDROCK_EXPORT" --json
python -m refutal repo check bedrock --workspace "$BEDROCK_EXPORT" \
  --approve-sha256 e9a6a99efc0163a9061af13f8528a1ba534efe10dd03b1b99056ebc5ad62135f \
  --timeout 120 --json
```

The shown source pin is for the unchanged Git archive recorded here. If the export differs, inspect it before considering a new pin. A successful native test run is evidence for the existing Bedrock tests, not proof of the standalone model.

Part of the [findings overview](README.md) across all five targets.
