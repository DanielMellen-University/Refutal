# Refutal

[![CI](https://github.com/DanielMellen-University/Refutal/actions/workflows/ci.yml/badge.svg)](https://github.com/DanielMellen-University/Refutal/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/DanielMellen-University/Refutal)](https://github.com/DanielMellen-University/Refutal/releases)

Refutal checks rules you name, such as "this queue never holds more than
three items", against recorded program states and against small pinned
models. When a rule breaks, it reports the first step that broke it and
saves a witness file. Trace and captured checker witnesses replay
offline, without the original program. A fuzz witness is different:
replaying it rebuilds the embedded reviewed harness and reruns the
stored input, so only replay fuzz witnesses you trust. The disposable
scratch directory used for that rebuild is not an operating-system
sandbox.

The current release is
[v1.0.0](https://github.com/DanielMellen-University/Refutal/releases/tag/v1.0.0).
Refutal needs Python 3.11 or later and no runtime packages. It checks
what the trace or model contains; a pass is **not** a proof about all
executions.

## Contents

- [What it does](#what-it-does)
- [Limits](#limits)
- [Quick start](#quick-start)
- [Install](#install)
- [Commands](#commands)
- [Examples](#examples)
- [Architecture](#architecture)
- [Configuration and results](#configuration-and-results)
- [Outcomes and exit codes](#outcomes-and-exit-codes)
- [Checkers at a glance](#checkers-at-a-glance)
- [Findings overview](#findings-overview)
- [Development](#development)
- [License](#license)

## What it does

- Checks recorded JSON traces against named rules: a field is present,
  equals a value, stays in an integer range, or never decreases.
- Runs opt-in native checkers on pinned local models: CBMC for C, Kani
  for Rust, TLC for TLA+, and fuzzing for reviewed harnesses. They never
  run unless you pass the matching `--allow-*` flag.
- Saves the first failure as a witness file. Trace and captured checker
  witnesses replay offline; a fuzz witness rebuilds and reruns its
  embedded reviewed harness and input, so replay only trusted fuzz
  witnesses.
- Explains saved results in plain numbered steps, and serves a local
  dashboard over saved results and witnesses.
- Plans and checks a small set of curated local repositories from a
  reviewed source pin, in disposable scratch space.
- Writes versioned JSON results with an honest outcome per check:
  `proved`, `counterexample`, `error` or `skipped`.

## Limits

- A pass covers only the supplied trace, model, bound and assumptions.
  It is not a proof about all executions, and a fuzz campaign that finds
  no crash is not a proof either.
- A missing native tool reports `skipped`, never a proof. Refutal does
  not download tools, models or dependencies.
- Native checkers and repository adapters run code you point them at.
  The disposable scratch directory is not an operating-system sandbox;
  only opt in for trusted, reviewed inputs.
- Inputs are bounded on purpose: file sizes, state counts, model counts
  and time limits are capped, and each adapter section below states its
  exact bounds.
- Witness files can contain recorded state data. Share only fixtures you
  are allowed to disclose.

## Quick start

From the repository root, with nothing installed:

```sh
python -m refutal list
python -m refutal run --output results.json --witness queue-witness.json
python -m refutal report results.json
python -m refutal explain results.json --check queue-counterexample
python -m refutal replay queue-witness.json
python -m refutal serve results.json queue-witness.json
```

The sample runs only synthetic local traces. Expect one proved check
(`queue-safe`) and one counterexample (`queue-counterexample`): the queue
exceeds capacity at step 2 in the second check, so the run still exits 0
unless you add `--strict`. Its witness includes steps 0-2, the rules and
the recorded failure. Replay evaluates it again without the original
files. It does not rerun a target application. The `serve` command is
last because it keeps running until you stop it; the others finish on
their own.

![Terminal output from the queue example: one proved check, one
counterexample at step 2, and a replay of the saved
witness](docs/demo.png)

The screenshot is the real output of `list`, `run` and `replay` on the
queue example. Regenerate it with `python docs/render_demo.py` (needs
Pillow; Refutal itself does not).

## Install

Refutal 1.0.0 needs Python 3.11 or later and no runtime packages.
From a checkout of this repository:

```sh
python -m pip install .
refutal --version
```

That installs the `refutal` command. Without installing, run
`python -m refutal` from the repository root instead. Run from the
repository root for the demo files, and use
`--config path/to/refutal.toml` to point at another suite.

Releases are published on GitHub, currently
[v1.0.0](https://github.com/DanielMellen-University/Refutal/releases/tag/v1.0.0),
with a wheel (`refutal-1.0.0-py3-none-any.whl`), a source archive and
checksums attached; download the wheel and run
`python -m pip install refutal-1.0.0-py3-none-any.whl` if you do not
want a checkout. The release history is in [CHANGELOG.md](CHANGELOG.md).

## Commands

| Command | What it does |
| --- | --- |
| `list` | List configured checks without running them. |
| `run` | Run checks from a `refutal.toml` suite. |
| `check` | Run cases from a direct JSON manifest. |
| `report` | Summarize saved JSON results by target. |
| `explain` | Explain saved results or a witness, offline. |
| `replay` | Reproduce a recorded witness; fuzz witnesses rebuild and rerun the reviewed harness. |
| `serve` | Serve the local dashboard over saved results. |
| `repo` | Plan or check an explicitly selected local project. |

`refutal --version` prints the version, and every command accepts
`--help`. `report`, `explain` and `serve` read saved evidence offline
and never rerun a checker or a target. `replay` is offline for trace
and captured checker witnesses, but a fuzz witness rebuilds and reruns
its embedded reviewed harness and input; only replay fuzz witnesses
you trust, because the disposable scratch directory is not an
operating-system sandbox.

## Examples

Every example under [examples/](examples/README.md) is synthetic and
local: the queue trace checks, plus one suite each for CBMC, Kani, TLC
and fuzzing. List any suite without running it, for example
`python -m refutal list --config examples/cbmc/refutal.toml`. The native
checkers stay off until you pass their explicit opt-in flag.

## Architecture

```mermaid
flowchart TD
    CLI["refutal/cli.py<br/>commands: list, run, check, report,<br/>explain, replay, serve, repo"]
    CFG["refutal/config.py<br/>refutal.toml suites (TOML and<br/>normalized config)"]
    MAN["refutal/suite.py run_manifest<br/>refutal/manifest.py<br/>direct JSON manifests"]
    TRACE["Trace checks<br/>refutal/invariants.py, runner.py"]
    NATIVE["Opt-in native adapters<br/>cbmc_*, kani_*, tlc_*, fuzz_*"]
    REPO["Repository adapters<br/>repo_*.py, pinned local checkouts"]
    OUT["Results and witnesses<br/>report.py, evidence.py, witness.py"]
    READ["Offline readers<br/>explain_*.py, dashboard_*.py"]
    CLI --> CFG
    CLI --> MAN
    CFG --> TRACE
    CFG --> NATIVE
    MAN --> TRACE
    CLI --> REPO
    TRACE --> OUT
    NATIVE --> OUT
    REPO --> OUT
    OUT --> READ
```

The package is plain Python with one module per concern and no runtime
dependencies. `cli.py` parses commands and prints results; `config.py`
loads and bounds the TOML suite and its normalized config
representation. The direct JSON manifest route is separate: `check`
goes through `suite.run_manifest`, which reads the manifest with
`manifest.read_manifest`. Each native adapter is
split the same way, for example `cbmc_source.py`, `cbmc_run.py`,
`cbmc_verdict.py` and `cbmc_witness.py`, so pinning, running, judging
and witness writing stay separate. Saved evidence is read back by the
`explain_*` and `dashboard_*` modules, which never rerun a checker.

## Configuration and results

A `refutal.toml` has `version = 1`, one or more `[[targets]]` tables with
a local name and `repo = "owner/name"`, and `[[checks]]` tables referencing
those target names. The `trace` adapter takes a local relative JSON path
and `[[checks.rules]]` tables. Run selected checks with repeatable
`--check NAME` flags. Target repository names are labels, not checkout
instructions. The TOML input and its normalized JSON representation are
both bounded to 8 MiB. Rule values (including nested ones) must be
JSON-compatible, with at most 100 digits per integer.

`run --json` prints a versioned result object; `--output` saves the same
object to a new file. Each result has the check name, target, outcome,
duration in milliseconds and tool versions. Outcomes are `proved`
(the supplied trace satisfies the rules, with `scope: "observed_trace"`),
`counterexample`, `error` and `skipped` (which includes unavailable
adapters with a reason). A violation warns without blocking by default;
`--strict` returns 1 for a counterexample. Invalid inputs and check errors
return 2. Explicit skips and unavailable adapters do not turn a result
into a proof.

`report` groups saved results by target, counts outcomes per target, and
prints a read-only `explain --stdout-only` command for each check.
`serve` starts a local web dashboard over one or more saved results
files, plus any saved witness files to attach to their counterexamples:

```sh
python -m refutal serve results.json queue-witness.json --port 8765
```

A witness is attached only when its case, scope, and recorded violation
exactly match one counterexample in the saved results; unmatched,
ambiguous, or duplicate witnesses are refused. The dashboard binds to a
numeric IPv4 loopback address (`127.0.0.1` by default), refuses
hostnames, IPv6, and non-loopback addresses, and rejects requests whose
`Host` header does not name the bound address. It lists the saved runs,
groups each run's checks by target with outcome filters, and shows an
attached witness's recorded steps step by step with its plain-English
explanation and a replay view naming `refutal replay <witness file>`.
Pages are self-contained: no external network calls, no hosted service,
and nothing reruns a checker or a target. `explain` prints a numbered
account of a saved result or witness and creates a new sibling such as
`results.json.explanation.txt`. It never overwrites an existing file.
Use `--stdout-only` to print without saving, and `--check NAME` to
select a check. Only the first failing check is written to `--witness`.
If a generated witness is too large for the replay reader, it isn't saved.

### Explain saved evidence offline

```sh
python -m refutal explain queue-witness.json
python -m refutal explain queue-witness.json --stdout-only
```

The command does not replay a witness, open referenced source files, run
a checker or target, or interpret saved text as instructions. Reports
often contain only a summary; the explanation says when ordered inputs
or state changes were not recorded. CBMC, Kani, fuzz and TLC witnesses
show their recorded event structure, known source basename and line,
and failed check where the evidence provides them. The numbering
starts at one; recorded event indices keep their original numbering.

The explanation omits literal inputs and state values, embedded source,
checker commands, and free-form failure details. Check labels and source
basenames are intended to be non-sensitive identifiers. Only select
trusted local evidence in a directory you own. The command rejects file
and directory links, reads at most 8 MiB, explains at most 256 witness
events, and limits output to 256 KiB. It describes what was recorded,
not a proven root cause or a new verification result.

## Outcomes and exit codes

| Outcome | Meaning | Exit code |
| --- | --- | --- |
| `proved` | The supplied trace or bounded model satisfied the rules; with scope `fuzz_campaign` it means only that no crash was found, which is not a proof. | 0 |
| `counterexample` | A recorded violation was found. | 0, or 1 with `--strict` |
| `skipped` | The check did not run, for example a missing tool. | 0 |
| `error` | Invalid input or an execution failure. | 2 |

A `proved` outcome names its scope, such as `observed_trace`,
`bounded_tlc_model` or `fuzz_campaign`. It never claims more than
that scope covers; in particular, a fuzz campaign that finds no
crash is not a proof.

## Optional advisory PR reports

Use `refutal run --warn-only` for a non-gating report on already observed
traces. A completed report with a recorded violation exits 0 but labels
it `WARNING COUNTEREXAMPLE` and reports its configured invariant, first
failing step, and observed detail. This is not a causal or step-by-step
counterexample explainer, and an observed pass is not a proof about
unobserved states. Skipped checks were not verified.

Configuration, invocation, authorization, and I/O errors still return
nonzero, including an error result alongside a real counterexample.
`--warn-only` is intentionally incompatible with `--strict` and the
`--allow-cbmc`, `--allow-kani`, `--allow-tlc` and `--allow-fuzz`
native checker flags.
The default and strict execution modes are unchanged. `--json` and
`--output` keep the existing schema and actual outcomes.

GitHub Actions output is explicit and optional:

```sh
python -m refutal run --warn-only --github-annotations \
  --github-summary "$GITHUB_STEP_SUMMARY"
```

`--github-annotations` emits only fixed-header, escaped warnings for
counterexamples (up to ten lines, including any omission notice). They go
to stderr so JSON on stdout remains valid. `--github-summary` appends a
bounded table and totals to an existing absolute regular file selected by
the caller; it neither creates nor replaces that file or the inputs.
The 1 MiB GitHub step limit applies. Keep the full JSON result when
detailed evidence is needed. See [GitHub's workflow commands and job
summary documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands).


The [non-installed example](templates/refutal-check.yml) requires explicit
approval from the destination owner before copying to `.github/workflows`.
Replace `REFUTAL_REVIEWED_SHA` with a full, reviewed Refutal commit that
includes advisory mode. The workflow checks out only that fixed revision
of the public Refutal repository, uses read-only permissions with no
secrets, and reads its synthetic example config and traces. It does
**not** evaluate the pull request's changes, check out its tree, run its
build commands, or interpret PR metadata as shell input.

Do not make the advisory job a required check or use it in place of an
existing required gate. Adapting the input to real PR evidence requires a
separate trusted-data design and owner review. Protect changes to workflow
files, keep action pins reviewed, and keep the summary path in the
runner-owned directory. See [GitHub's secure-use reference](https://docs.github.com/en/actions/reference/security/secure-use).


## Checkers at a glance

| Adapter | Input | Opt-in | Missing tool |
| --- | --- | --- | --- |
| `trace` | Recorded JSON states | none | n/a |
| `cbmc` | Pinned standalone C model | `--allow-cbmc` | `skipped` |
| `kani` | Pinned standalone Rust model | `--allow-kani` | `skipped` |
| `tla` | Pinned TLA+ model and config | `--allow-tlc` | `skipped` |
| `fuzz` | Pinned reviewed harness | `--allow-fuzz` | `skipped` |

Native checkers never run by default, never download tools, and a
skip is never reported as a proof. Each adapter section below states
its exact bounds and what a completed result does and does not cover.

## Trace and direct JSON manifest v1

The lower-level `check` command also accepts a direct UTF-8 JSON manifest with `version: 1` and an ordered `cases` array.
Each trace case has a unique `name`, `adapter: "trace"`, a relative `trace`
path rooted beside the manifest, and ordered `checks`. The trace is a
nonempty JSON array of state objects in observed order. A check names one
top-level `field`, a unique `name`, and a `rule`:

| Rule | Condition |
| --- | --- |
| `present` | The field exists; null counts as present. |
| `equals` | The value equals the check's `expected` JSON value, ignoring object key order but keeping JSON types distinct. |
| `integer_range` | The field is an integer in inclusive bounds `minimum` and `maximum`. |
| `nondecreasing` | The field is an integer that does not decrease across adjacent steps. |

The first failing step wins, with manifest check order breaking ties. A
case can add `skip` with a reason. Planned adapters `cbmc`, `kani`, `tla`,
and `fuzz` accept a case name but report **unavailable** and never execute a
tool. Configured `cbmc`, `kani`, `tla` and `fuzz` checks run only through
`run` with their explicit opt-in flag. Invalid input reports **error**, not **fail**. Inputs are capped at
8 MiB per JSON document, 10,000 states per trace, 256 cases per manifest,
64 invariants per case, and 100 digits per integer. No arbitrary code,
network fetches or other repository access occur.

Use `--json` on either command for a versioned structured report. `check`
returns 0 for a completed run, including a non-blocking violation, 1 for a
violation with `--strict`, and 2 for invalid inputs or execution errors.
A successful `replay` returns 0 even though it reproduced a failure. An
inconsistent witness returns 2. `--witness` writes only the first failing
case to a new file and will not overwrite an existing file. A witness may
contain state data, so share only fixtures you are authorized to disclose.


## Local repository adapters

`refutal repo list` shows the seven curated targets: Relic and Wiretap (C),
Bedrock, Ballot and Silicon (Rust), MONOLITH (C++), and M0N0LITH-2 (Relic).
The recipes use CMake/CTest or locked, offline Cargo. M0N0LITH-2 requires a
trusted Relic host, built from that checkout's pinned version, on PATH. Its
path is passed explicitly to CMake and omitted from the displayed arguments.

MONOLITH's stock build downloads a header even for its headless suite. It is
available for read-only planning, but checks report `skipped` until a reviewed
offline recipe is available. CI exercises the C++ contract on a synthetic,
dependency-free project. Ballot's optional Git dependency can be unavailable
to a fresh private Cargo home even under `--offline`; in that case the
adapter reports a build-stage error and does not fetch the dependency. On
Windows use a Visual Studio developer command prompt for C/C++ and MSVC Rust
builds so the Microsoft compiler, linker, SDK and NMake tools are available.

```sh
refutal repo plan wiretap --workspace /path/to/local/projects --path Wiretap
# Review the checkout and build instructions before supplying the printed pin.
refutal repo check wiretap --workspace /path/to/local/projects --path Wiretap \
  --approve-sha256 "$REVIEWED_SHA256" --json
```

Use a workspace that is a real local directory, and a normalized relative
path using forward slashes (or omit `--path` to use the workspace itself).
Planning reads the named checkout, verifies source markers, prints the
declared argument vectors, and hashes the source bytes and path layout. It
does not start a tool. The approval hash is for that inspected checkout;
recompute it after a deliberate source change. Without a pin or with missing
tools, `check` reports `skipped` and does not start a command. A stale pin
reports an error. Missing tools include an installation hint; Refutal does not
fetch or install tools or dependencies.

An approved check copies the pinned tree into disposable scratch outside the
checkout. The adapter executes only its fixed argument vectors in that copy,
with private home/temp directories and without inherited application tokens.
It will not clone, push, or update a target repository. Hidden metadata,
private-key file types, and common generated directories aren't copied. The
snapshot rejects visible links and nonregular entries and bounds traversal and
bytes. This is **not a sandbox**: build and test definitions can execute code
with your permissions. Pin only a trusted, reviewed checkout and use external
isolation for anything less trusted. Offline Cargo does not make arbitrary
build scripts safe; dependencies must already be usable without a download.

Results are `passed`, `skipped`, `failed` (ordinary repo tests failed), or
`error`, with exit codes 0, 0, 1 and 2 respectively. A passing result is not a
verification proof. `--json` includes each bounded command output and any
declared bounded artifacts collected from scratch, such as CTest's log.
Known tool paths and the scratch path are redacted; artifact sizes and hashes
refer to the original bytes. Share reports only after reviewing their contents. The default limit is 120
seconds per command; use `--timeout` to set 1–600 seconds. The existing trace
commands do not invoke repository adapters and still work without compilers.

## Bounded C model checking with CBMC

This adapter checks a standalone C harness associated with Relic or Wiretap.
Neither a target label nor the TOML config triggers a checkout or builds or
executes the C source as a native program. With a reviewed source digest **and**
an explicit `--allow-cbmc`, Refutal runs a preinstalled
[CBMC 6.x](https://github.com/diffblue/cbmc/releases) on a disposable copy of
one C file. A compatible local C preprocessor may also be needed. Refutal
does not install tools or download any dependencies. Only opt in for trusted
models and tools; the disposable directory is not an operating-system
sandbox. Harnesses must not depend on other project files.

```sh
refutal run --config examples/cbmc/refutal.toml --check sample-pass --allow-cbmc --strict
refutal run --config examples/cbmc/refutal.toml --check sample-fail --allow-cbmc \
  --strict --witness cbmc-counterexample.json
refutal replay cbmc-counterexample.json
```

The examples use synthetic arithmetic assertions and do not exercise a real
target checkout. Each `[checks.cbmc]` table names a portable relative
`source` file and its lowercase SHA-256 (`sha256`). The `unwind` limit is
1–128 (default 8), and `timeout` is 1–120 seconds per invocation (default 30).
Select from `bounds`, `pointer`, `overflow` (signed and unsigned), and
`assertions`; all four are enabled by default. There are no arbitrary extra
tool flags. Review changes to the model before updating its digest.

A missing CBMC or an unwind limit without a valid model counterexample
produces a clear skip, not a proof. A model counterexample is still reported
when a separate branch exceeds its unwind bound; the full verification is
then marked incomplete. Other invocation or parsing failures are errors. A completed proof applies
only to the checked properties under the selected model, bound and assumptions;
it is not a proof about all repository code. Counterexamples preserve inputs,
ordered trace events and the failing line. Mark model inputs with
`__CPROVER_input` to include them in the witness input list. Replay validates and reproduces the
captured evidence without running C or CBMC again. It does not independently
prove that the original model execution occurred. Review data before sharing
witness files. Without `--strict`, a reported counterexample remains
nonblocking; errors are always nonzero. Native fixture tests are skipped if
CBMC is not installed.

## Bounded Rust proofs with Kani

A `[checks.kani]` table specifies one trusted standalone Rust file
(`source`), its lowercase SHA-256 (`sha256`), and optional `unwind`
(1–64, default 8) and `timeout` (1–120 seconds per harness, default 90).
Target labels are Bedrock, Ballot or Silicon, but no target repo is cloned
or used. A model can have up to eight explicit top-level, zero-argument
`#[kani::proof]` functions, optionally protected by `#[cfg(kani)]`. Each gets
its own exact `cargo kani` run and a result named `check::harness`. Only
the listed proof attributes are accepted; directly visible includes, custom
macro definitions and ambient environment macros are rejected. This lexical
validation is not a compiler or a filesystem sandbox. Review the approved
source for indirect imports or access to other files. A run may opt into at
most two models; narrow it with `--check` when needed.

This adapter targets the [Kani 0.69.0](https://github.com/model-checking/kani/releases/tag/kani-0.69.0)
Linux release and its 0.1.0 JSON export schema. Set up Kani separately.
The adapter looks for an already-complete release in `~/.kani` or an
absolute `KANI_HOME`, then dispatches to the installed release driver
without invoking the downloading proxy. Unsupported hosts or a missing
installation skip without accessing model source. Every authorized run
gets a private crate with no dependencies or build script, offline Cargo,
bounded time and bounded output. Use only a reviewed model and trusted
preinstalled tools; scratch isolation is not an operating-system sandbox.

```sh
refutal run --config examples/kani/refutal.toml --allow-kani --strict --witness rust-counterexample.json
refutal replay rust-counterexample.json --rust-test replay.rs
```

The fixture contains one passing and one intentionally failing arithmetic
harness. `--allow-kani` is required to check either one. A completed Kani
proof only covers the reviewed model, assumptions, checks and unwind bound.
An incomplete or vacuous result is not a proof. Counterexamples retain
the failing check and model line when recorded. When Kani supplies a single
recognizable concrete test with an exact check label and no ambiguous cover
evidence, the witness retains bounded byte vectors. Refutal emits fresh Rust source from those numeric values;
it does not run or copy code from solver output. If Kani cannot reconstruct
values, JSON replay still works but emits no test.

To run a generated test yourself, inspect it and append it to the same
module as the original reviewed harness in a disposable fixture crate.
Use the **same Kani version and architecture** and its documented
[`cargo kani playback -Z concrete-playback`](https://model-checking.github.io/kani/reference/experimental/concrete-playback.html)
command. Refutal does not compile or execute the exported test. Without
`--strict`, an ordinary counterexample remains nonblocking.

## Temporal models with TLC

The `tla` adapter checks an explicitly chosen, independently reviewed finite
TLA+ model. Use a trusted installed Java runtime and a compatible standalone
[TLC 1.8.0 release jar](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0).
Set `REFUTAL_TLC_JAR` to the absolute local jar path and
`REFUTAL_TLC_JAR_SHA256` to its independently reviewed lowercase SHA-256. The
adapter does not download either tool. With neither variable set or the local
tool missing, it reports a skip. A partial configuration or stale input pin
reports an error.

In `[checks.tla]`, set `spec` and `config` to relative `.tla` and `.cfg`
paths under the TOML directory and `spec_sha256`, `config_sha256` to their
exact-byte hashes. `timeout` is 1–60 seconds per invocation, default 30; select
at most two opted-in models per invocation of Refutal. The module name must
match its filename. It may use the supported bundled mathematical modules
Naturals, Integers, Reals, FiniteSets, Sequences and Bags, but must not depend
on another local file, Java override or an I/O module. TLC must report full
states and leave deadlock checking enabled. TLC options are fixed, not user
command strings.

```sh
refutal list --config examples/tla/refutal.toml
refutal run --config examples/tla/refutal.toml --check sample-pass --allow-tlc --strict
refutal run --config examples/tla/refutal.toml --check sample-fail --allow-tlc \
  --strict --witness tlc-witness.json
refutal replay tlc-witness.json
```

Refutal only invokes TLC with `--allow-tlc`. It copies pinned bytes to
disposable scratch, runs one worker with a JVM heap, time and captured output
budget, disables TLC's execution statistics and does not forward ambient Java
flags or application credentials. This is **not an OS sandbox**, and lexical
preflight is not an independent TLA+ parser. Review the exact model, config,
jar and local Java before opting in; use external isolation for untrusted
inputs. No real target checkout is used or verified.

A completed, nonempty exploration yields `proved` with scope
`bounded_tlc_model`, the reported TLC version, input pins and time limit.
That result applies to the configured finite model and its enabled checks,
not arbitrary inputs or production code. A timeout is a skip with no proof.
Invalid sources, environment errors and incomplete or inconsistent solver
output are errors. Invariant/property, deadlock and liveness failures can
produce the first failure witness; states contain an initial variable map
and subsequent changed variables as opaque TLA+ value text. Liveness traces
also retain a loop target or stutter marker. Replay validates the capture and
reconstructs the deltas without TLC, spec files or executable code; it does
not rerun the check or authenticate the original solver. Share only reviewed
witness data. Native fixture tests run only if a reviewed local TLC jar is
provided; the normal CI parser, outcomes and replay use synthetic transcripts.

## Fuzzing reviewed harnesses

A `fuzz` check runs a fuzzer against one reviewed harness and keeps the first
failing input as a replayable counterexample. It runs only with
`--allow-fuzz`. Each `[checks.fuzz]` table names a portable relative `source`
file, its lowercase SHA-256 (`sha256`) and a `language` (`c`, `cpp`, `rust`
or `python`). Optional fields are `engine` (`auto`, `builtin`, `libfuzzer`,
`afl` or `cargo-fuzz`), `seed` (0 to 2^31-1, default 1), `time_budget` in
seconds (1 to 120, default 5) and `max_len` (1 to 4096, default 64).

`auto` picks libFuzzer for C and C++ when clang is installed, cargo-fuzz for
Rust when it is installed, and otherwise the built-in runner. The built-in
runner compiles C, C++ or Rust harnesses (or runs a Python harness with the
current interpreter) and feeds seeded, mutated inputs to the program as a
file path argument. Those harnesses exit nonzero or abort on a crash or
invariant failure. libFuzzer harnesses define `LLVMFuzzerTestOneInput`.
cargo-fuzz harnesses use the usual `fuzz_target!` form and build offline, so
their dependencies must already be cached.

```sh
refutal run --config examples/fuzz/refutal.toml --check python-crash --allow-fuzz   --strict --witness fuzz-counterexample.json
refutal replay fuzz-counterexample.json
```

Crashing inputs are minimized with libFuzzer `-minimize_crash=1`, `afl-tmin`
or `cargo-fuzz tmin` when that minimizer is available, then checked again.
Otherwise, and for the built-in runner, a deterministic delta minimization
shrinks the input while it still fails. The witness stores the minimized
input, the original input, the harness bytes and pin, the engine, seed, time
budget, the fuzz command, the replay command template, the failure kind and
the minimization method.

Unlike the captured checker witnesses, `replay` of a fuzz counterexample
rebuilds the stored harness and reruns the stored input. It succeeds (exit 0,
status `fail`) only when the same failure kind happens again. An input that
no longer fails, a different failure, a changed harness digest or a missing
tool returns 2. A campaign that finds no crash reports `proved` with scope
`fuzz_campaign` and says that no crash is not a proof. Missing compilers or
fuzzers report `skipped` with the missing tool. Builds and runs happen in a
disposable directory with a private environment. This is not a sandbox, so
opt in only for trusted harnesses.

## Findings overview

Bounded target reports for Relic, Bedrock, Silicon, Ballot, and MONOLITH
are collected in [findings/README.md](findings/README.md), with one row
per target, the adapter and result for each run, and links to the
per-target reports. Native checkers were not run in those five runs, so
the overview claims no proof and no target bug.

## Development

```sh
python -m unittest discover -s tests -v
python -m ruff check .
```

The test suite is the same one CI runs on Linux and Windows with Python
3.11 and 3.12. Native fixture tests skip when their tool is not
installed, so a green local run without CBMC, Kani or TLC means those
paths were skipped, not verified. See [CONTRIBUTING.md](CONTRIBUTING.md)
before sending changes.

## License

[MIT](LICENSE). Release history: [CHANGELOG.md](CHANGELOG.md).

