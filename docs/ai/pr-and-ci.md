# Pull requests and CI

## Pull requests

- One purpose per pull request, and pull requests side by side from `main` rather than stacked: rules 2 and 3 of
  the [code standard](./code-standard.md#2-scoped).
- **Title**: a Conventional Commit, `type: description` or `type(scope): description` (`!` before the colon for a
  breaking change). The allowed types are the `changelog-sections` of
  [`release-please-config.json`](../../release-please-config.json); the `pr-title` job of
  [`pr-checks.yml`](../../.github/workflows/pr-checks.yml) rejects any other, because release-please would ignore the
  change. `main` is squash-only: the title becomes the commit and the changelog line, so write it for a user of the
  library.
- **Body**: what changes and why, how it was verified, and anything left for later. The repository is public:
  nothing about a security or money problem ([`governance.md`](./governance.md#security)).
- Do not edit `CHANGELOG.md` or the version: release-please does ([`workflows/release.md`](./workflows/release.md)).
- A user-visible change updates [`README.md`](../../README.md) in the same pull request.

## Local gates

Run before opening the pull request, and fix what fails:

```bash
make all
```

It runs `lint`, `typecheck`, `check-format`, `test` and `docs`, as CI does.

## CI

[`static-code-checks.yml`](../../.github/workflows/static-code-checks.yml) runs on every pull request to `main` and
every push to it:

| Job | Runs | Pythons |
| --- | ---- | ------- |
| `format` | `make check-format` | 3.10 to 3.13 |
| `lint` | `make lint` | 3.10 to 3.13 |
| `typecheck` | `make typecheck` | 3.13 |
| `test` | `make test`, with the test-venue secrets | 3.10 to 3.13 |
| `docs` | `make docs` | 3.10 to 3.13 |
| `checks-pass` | fails unless every job above succeeded | |

[`pr-checks.yml`](../../.github/workflows/pr-checks.yml) runs `pr-title` and its summary `pr-checks-pass` when a pull
request is opened, edited or pushed.

`main` requires `checks-pass` and `pr-checks-pass`, on a branch up to date with `main`, plus resolved review
threads and CodeQL. A new job is added to the `needs` of its summary job, so it becomes required without touching
the branch rules.

## Limits

The gate only gets stricter: a limit is never relaxed, and a suppression (`# pylint: disable`, `# type: ignore`, a
pydocstyle ignore) is never added to get to green (rule 11). Today: pylint at its defaults plus
[`.pylintrc`](../../.pylintrc), mypy with no suppression, pydocstyle with full coverage.
