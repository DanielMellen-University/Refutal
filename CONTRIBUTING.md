# Contributing

From the repository root, run `python -m unittest discover -s tests -v`
with Python 3.11 or later. The built-in tools and tests need no third-party
Python packages or target repository checkouts.

Keep fixtures synthetic and deterministic. Do not add captured secrets,
host-specific paths, or downloaded executables to the test suite.

Before submitting a PR, run the example commands in README and record the
actual CI state. Keep one feature in scope. Add portable tests for each new
invariant, input kind or result status.

CI also runs Ruff on both platforms. To match its lint step locally:

```sh
python -m pip install ruff==0.11.13
python -m ruff check .
```


For local repository adapters, keep tool arguments declared in code, keep
inspection read-only, and exercise real build/run stages with the tiny projects
under `tests/repo_fixtures`. CI requires CMake/CTest and Rust/Cargo. The Relic
fixture uses a compiled host-protocol fixture in CI, not a full Relic
interpreter; set `REFUTAL_TEST_REAL_RELIC=1` with a trusted real host on PATH to
run that integration locally. Never run unrelated projects to test the runner.

For RF-003, use only the small pinned C models in `examples/cbmc`. Native
CBMC fixture tests run when a trusted CBMC 6.x is already on PATH and
otherwise skip. Do not install a model checker during shared CI. The
portable tests also cover the parser, process boundaries, and witness replay
with synthetic JSON transcripts, independently of tool availability.

For RF-004, keep native Kani checks limited to the checked-in standalone
Rust fixture. Do not install Kani during CI. When the supported release is
absent its test skips, but portable result parsing and disabled-by-default
CLI checks still run. The generated-Rust fixture requires the CI runner's
local Rust compiler and tests a trusted playback stub, not Kani itself.

## Releases

Follow [RELEASE.md](RELEASE.md). Version bumps touch both
`pyproject.toml` and `refutal/__init__.py`, and every release gets a
changelog section before the release-prep pull request opens.
