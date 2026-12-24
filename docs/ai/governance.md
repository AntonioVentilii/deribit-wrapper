# Governance

## Truth hierarchy

Highest wins:

1. The code on `main`.
2. CI: the workflows under [`.github/workflows/`](../../.github/workflows/) and the checks `main` requires.
3. `CODEOWNERS` (none yet: Antonio reviews everything).
4. These pages.
5. [`AGENTS.md`](../../AGENTS.md) and the [code standard](./code-standard.md).
6. Tool layers: [`CLAUDE.md`](../../CLAUDE.md) and any other.

A contradiction is a bug in the lower source: stop and ask, or fix the lower one in its own change.

## Protected paths

Read freely; change only when the task asks for it.

| Path | Why |
| ---- | --- |
| `version` in [`pyproject.toml`](../../pyproject.toml), [`.release-please-manifest.json`](../../.release-please-manifest.json), [`CHANGELOG.md`](../../CHANGELOG.md) | The release number and its notes: release-please writes them in its release pull request ([`workflows/release.md`](./workflows/release.md)). Never by hand. |
| `dependencies` and `requires-python` in [`pyproject.toml`](../../pyproject.toml), [`requirements.txt`](../../requirements.txt) | What every installer of the library gets, and which Pythons it promises. A new runtime dependency needs Antonio's yes (rule 12). |
| [`.github/workflows/publish-to-pypi.yml`](../../.github/workflows/publish-to-pypi.yml) | It publishes to PyPI with the `PYPI_API_TOKEN` secret on every `v*` tag. |
| [`.github/workflows/release-please.yml`](../../.github/workflows/release-please.yml), [`release-please-config.json`](../../release-please-config.json) | They make releases with the release bot's token. The config's `changelog-sections` are the allowed title types, which [`pr-checks.yml`](../../.github/workflows/pr-checks.yml) repeats. |
| [`.github/workflows/static-code-checks.yml`](../../.github/workflows/static-code-checks.yml), [`.github/actions/`](../../.github/actions/), [`Makefile`](../../Makefile), [`.pylintrc`](../../.pylintrc), [`.pydocstyle`](../../.pydocstyle), [`.jscpd.json`](../../.jscpd.json), [`.github/scripts/`](../../.github/scripts/), `[tool.mypy]` and `[tool.ruff.lint]` in [`pyproject.toml`](../../pyproject.toml), [`requirements-dev.txt`](../../requirements-dev.txt) | The quality gate: its limits only get stricter ([`pr-and-ci.md`](./pr-and-ci.md)). |
| The `test` job's `TEST_CLIENT_ID` / `TEST_CLIENT_SECRET` secrets | Test-venue credentials for the live tests. Never print them, never point them at production. |
| [`LICENSE`](../../LICENSE) | MIT; never change it. |

The rules of `main` (squash only, required checks `checks-pass` and `pr-checks-pass` up to date with `main`,
resolved review threads, CodeQL, Copilot review) live in the repository settings, not in a file. Only Antonio
changes them.

## What an agent may do without asking

- Change the modules under `deribit_wrapper/`, the tests and these docs within the scope of the task.
- Run `make all` locally.
- Call public endpoints of the test venue while investigating.

## What an agent must ask about first

- Merging anything: Antonio merges every pull request by hand.
- Pushing a tag or publishing to PyPI: a `v*` tag is a release.
- A change to the public API: a removed or renamed name, a changed signature, default or return shape, an
  exception type a caller may catch. `env='prod'` and `simulated=True` as defaults are part of it.
- How errors and retries behave on a trading or account call: what an order call returns when the venue
  refuses it, which codes are retried and how.
- Deleting a file, a function, a dependency or a configuration.
- A new dependency, a new module or package.
- Permissions, tokens and secrets: workflow `permissions:`, the release bot, the PyPI token.
- Any call to a private endpoint, and any call to the production venue: they act on a real account.

## Security

The repository is public. A security problem or a way to lose money (a leaked secret, an order sent when it
should not be, a wrong amount or side) is never described in a pull request, an issue or a comment: tell
Antonio privately. He decides how it lands (a private advisory, a private fork).

## Meta-update map

Update the page in the same pull request as the change that makes it stale.

| When the change | Update |
| --------------- | ------ |
| adds, moves or splits a module | [`structure.md`](./structure.md), the layout in [`AGENTS.md`](../../AGENTS.md) |
| adds a public helper, constant, type or exception, or a test helper | [`reusability.md`](./reusability.md) |
| adds or changes a pattern, or removes an anti-pattern | [`patterns.md`](./patterns.md) |
| wraps a new endpoint or changes simulated mode | [`patterns.md`](./patterns.md), and [`README.md`](../../README.md) for the user-facing list |
| changes how tests are written or run | [`testing.md`](./testing.md) |
| changes a CI check, a limit or a make target | [`pr-and-ci.md`](./pr-and-ci.md), the commands in [`AGENTS.md`](../../AGENTS.md), [`CONTRIBUTING.md`](../../CONTRIBUTING.md) |
| changes the release flow | [`workflows/release.md`](./workflows/release.md) |
| adds a kind of change worth a recipe | a page under [`workflows/`](./workflows/) and a line in [`README.md`](./README.md) |
| changes a rule of the standard | [`code-standard.md`](./code-standard.md): a pull request of its own |
