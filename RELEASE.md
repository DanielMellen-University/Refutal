# Releasing Refutal

Release preparation and publishing are separate steps. Builders
prepare a release-prep pull request; only the publisher creates the
version tag and the GitHub release.

## Prepare

1. Set the version in `pyproject.toml` and `refutal/__init__.py`.
   `tests/test_release.py` fails if they disagree.
2. Move the changelog entries under the new version heading in
   `CHANGELOG.md`.
3. Run the full suite and the README example commands:

   ```sh
   python -m unittest discover -s tests
   python -m refutal --version
   python -m refutal run --json
   ```

   Record any environment-only failures, such as a missing native
   checker, instead of claiming they passed.
4. Open the pull request from a prefixed branch with at least 20
   real commits. Merge normally, never squash, only after green CI
   on the exact head and an independent PASS on that head.

## Publish

The publisher tags the merged release commit `v<version>`, creates
the GitHub release from the changelog section, and verifies the tag
points at the merge commit. Builders do not tag or publish.
