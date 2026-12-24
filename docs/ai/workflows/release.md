# How a release reaches PyPI

Nobody bumps the version or edits `CHANGELOG.md` by hand.

1. Every push to `main` runs [`release-please.yml`](../../../.github/workflows/release-please.yml). From the
   Conventional Commit titles merged since the last tag, release-please opens or updates one pull request titled
   `chore(release): vX.Y.Z`, which bumps `version` in [`pyproject.toml`](../../../pyproject.toml),
   [`.release-please-manifest.json`](../../../.release-please-manifest.json) and [`CHANGELOG.md`](../../../CHANGELOG.md).
2. Before 1.0 ([`release-please-config.json`](../../../release-please-config.json)): a breaking change bumps the
   minor version, anything else the patch. Every allowed title type has a changelog section, so any merged pull
   request leads to a release pull request.
3. Antonio merges the release pull request when he wants to ship.
4. release-please then tags `vX.Y.Z` and creates the GitHub release, with the release bot's token so the tag
   triggers other workflows.
5. The tag runs [`publish-to-pypi.yml`](../../../.github/workflows/publish-to-pypi.yml): it builds the sdist and
   wheel and uploads them with the `PYPI_API_TOKEN` secret.

An agent never merges the release pull request, pushes a `v*` tag or uploads to PyPI.
