# AGENTS.md

The entry point for every agent working in this repository. The pages under [`docs/ai/`](./docs/ai/) hold the
detail; this page says where to look.

## What this is

`deribit-wrapper` is a public Python library on PyPI (`deribit_wrapper`) that wraps the
[Deribit](https://docs.deribit.com/) JSON-RPC API: market data, account management and trading, against the
production or the test venue. The user-facing docs are [`README.md`](./README.md); contributor setup is in
[`CONTRIBUTING.md`](./CONTRIBUTING.md).

The library can move real money. Two constructor arguments decide what a call touches:

- `env` (`'prod'` by default, or `'test'`) picks the venue for every call, reads included.
- `simulated` (`True` by default) makes the state-changing trading calls (`order`, `market_order`, `bulk_order`,
  `close_position`, `cancel_orders`) build a local result instead of sending anything.

## Commands

Python 3.10 or newer. Set up as [`CONTRIBUTING.md`](./CONTRIBUTING.md#development-setup) says, then:

| Command | What it runs |
| ------- | ------------ |
| `make format` | `ruff format .` |
| `make check-format` | `ruff format --check .` |
| `make lint` | `pylint deribit_wrapper` (config in [`.pylintrc`](./.pylintrc)) |
| `make ruff` | `ruff check .`: lint rules and size limits (config in [`pyproject.toml`](./pyproject.toml)) |
| `make typecheck` | `mypy` (config in [`pyproject.toml`](./pyproject.toml)) |
| `make test` | `pytest` with coverage of `deribit_wrapper` |
| `make docs` | `pydocstyle deribit_wrapper` (config in [`.pydocstyle`](./.pydocstyle)) |
| `make duplication` | `jscpd` (config in [`.jscpd.json`](./.jscpd.json); needs Node) |
| `make file-length` | every Python file under 300 lines, or its cap |
| `make dashes` | no em dash, no spaced en dash |
| `make all` | every check CI gates on |

## Layout

```
deribit_wrapper/        the package (one class per topic, each inheriting the previous)
  base.py               DeribitBase: environment and API URL
  authentication.py     Authentication: credentials, tokens, _request and API error handling
  signing.py            private key loading and message signatures
  market_data.py        MarketData: instruments, tickers, books, price history; instrument name helpers
  account_management.py AccountManagement: summaries, API keys, subaccounts, positions, logs
  trading.py            Trading: margins, orders, simulated mode, cancellations, trade history
  core.py               DeribitClient: the public client (exported from __init__.py)
  utilities.py          type aliases, defaults and conversion helpers
  exceptions.py         the library's exception and warning types
tests/                  pytest suite, organized by module; shared stand-ins in helpers.py
dev_scripts/            manual scripts against the real API (not shipped, not run by CI)
.github/workflows/      CI, PR title check, release-please, PyPI publish
.github/scripts/        the file-length and dash checks of the quality gate
```

The direction of dependencies and where new code goes: [`docs/ai/structure.md`](./docs/ai/structure.md).

## The code standard

Every change follows [`docs/ai/code-standard.md`](./docs/ai/code-standard.md). Cite a rule by number and name
("rule 5, one value, one place"). What this repository adds to it:

- **No real orders, ever.** Tests and agents never call a private endpoint on the production venue. Unit tests
  mock `_request`; the only live tests run on the test venue and skip without `TEST_CLIENT_ID` and
  `TEST_CLIENT_SECRET` ([`docs/ai/testing.md`](./docs/ai/testing.md)). The `dev_scripts/` are run by a person,
  never by an agent.
- **A new state-changing trading call honours `simulated`** and returns a local result in the same shape as the
  live one, without touching a private endpoint ([`docs/ai/patterns.md`](./docs/ai/patterns.md#simulated-mode)).
- **Every HTTP call goes through `Authentication._request`**, so the timeout, the auth header and the error
  handling stay in one place.
- **The public API is a contract.** `DeribitClient`, its methods, their arguments and what they return are used
  by other people's code. A change that breaks them needs Antonio's yes first
  ([`docs/ai/governance.md`](./docs/ai/governance.md)).
- **The repository is public.** A security or money problem is never written in a pull request, an issue or a
  comment: tell Antonio privately.

## Before you start

| You are about to | Read first |
| ---------------- | ---------- |
| wrap a new Deribit endpoint | [`docs/ai/workflows/add-endpoint.md`](./docs/ai/workflows/add-endpoint.md) |
| handle a new API error code or change a retry | [`docs/ai/workflows/handle-an-api-error.md`](./docs/ai/workflows/handle-an-api-error.md) |
| add a helper, constant, type or exception | [`docs/ai/reusability.md`](./docs/ai/reusability.md) |
| add a module or move code between modules | [`docs/ai/structure.md`](./docs/ai/structure.md) |
| write or change a test | [`docs/ai/testing.md`](./docs/ai/testing.md) |
| open a pull request | [`docs/ai/pr-and-ci.md`](./docs/ai/pr-and-ci.md) |
| cut a release | [`docs/ai/workflows/release.md`](./docs/ai/workflows/release.md) |
| touch CI, packaging or release config | [`docs/ai/governance.md`](./docs/ai/governance.md) |

## Truth hierarchy

The code on `main` wins, then CI, then these docs; the full order is in
[the code standard](./docs/ai/code-standard.md#truth-hierarchy). A contradiction is a bug in the lower source.

## Keeping these docs true

A pull request that adds a pattern, a shared piece of code, a convention or a workflow updates the matching page
in the same pull request (rule 13). [`docs/ai/governance.md`](./docs/ai/governance.md#meta-update-map) maps each
kind of change to its page.
