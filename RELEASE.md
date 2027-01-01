# Releasing Refutal

A maintainer checklist for preparing and publishing a release.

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
4. Review the release diff, then merge it once CI passes on the
   pull request.

## Publish

Tag the merged release commit `v<version>`, create the GitHub
release from the changelog section for that version, and verify
the tag points at the merge commit.
