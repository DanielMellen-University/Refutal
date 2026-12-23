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
