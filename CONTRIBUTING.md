# Contributing

From the repository root, run `python -m unittest discover -s tests -v`
with Python 3.10 or later. The built-in tools and tests need no third-party
Python packages or target repository checkouts.

Keep fixtures synthetic and deterministic. Do not add captured secrets,
host-specific paths, or downloaded executables to the test suite.
