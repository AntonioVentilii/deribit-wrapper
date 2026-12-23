# Structure

## The package

`deribit_wrapper/` is one chain of classes, one module per topic of the Deribit API. Each class inherits the
one before it, so `DeribitClient` has every method:

```
DeribitBase (base.py)
  -> Authentication (authentication.py)
    -> MarketData (market_data.py)
      -> AccountManagement (account_management.py)
        -> Trading (trading.py)
          -> DeribitClient (core.py)
```

| Module | Owns |
| ------ | ---- |
| [`base.py`](../../deribit_wrapper/base.py) | The environments (`test`, `prod`), their URLs and the API path; the instance name. |
| [`authentication.py`](../../deribit_wrapper/authentication.py) | Credentials and the choice of the auth method, the token lifecycle, the HTTP session, `_request`, the API error handling and retries, and the `/public` platform endpoints (time, status, test). |
| [`signing.py`](../../deribit_wrapper/signing.py) | Private key loading and message signatures, as functions without state. |
| [`market_data.py`](../../deribit_wrapper/market_data.py) | `/public` market endpoints: currencies, instruments, tickers, book summaries, chart history; the instrument name helpers `name_instrument`, `name_option`, `name_future`. |
| [`account_management.py`](../../deribit_wrapper/account_management.py) | `/private` account endpoints: account summary, margin model, API keys, subaccounts, positions, transaction log, portfolio margins. |
| [`trading.py`](../../deribit_wrapper/trading.py) | `/private` trading endpoints: margins, order state and trades, orders, closing positions, cancellations; simulated mode. |
| [`core.py`](../../deribit_wrapper/core.py) | `DeribitClient`, the one public entry point ([`__init__.py`](../../deribit_wrapper/__init__.py) exports only it). |
| [`utilities.py`](../../deribit_wrapper/utilities.py) | Type aliases, `Literal` choices and their lists, date defaults, pure conversion helpers. |
| [`exceptions.py`](../../deribit_wrapper/exceptions.py) | Every exception and warning type the library raises. |

Outside the package:

| Folder | Holds |
| ------ | ----- |
| [`tests/`](../../tests/) | The pytest suite, organized by module, with its shared stand-ins in `helpers.py` ([`testing.md`](./testing.md)). |
| [`dev_scripts/`](../../dev_scripts/) | Scripts a person runs by hand against the real API. Not packaged (`[tool.setuptools.packages.find]` includes only `deribit_wrapper*`), not linted by pylint, not run by CI. |
| [`.github/`](../../.github/) | Workflows, the two composite actions (`prepare`, `needs_success`), the scripts of the quality gate and Dependabot. |

## Where new code goes

- A new endpoint: in the class of its topic, next to the endpoints like it
  ([`workflows/add-endpoint.md`](./workflows/add-endpoint.md)). Market data is `/public`, account and trading are
  `/private`.
- A new API error code or retry: in `Authentication._can_retry` when a request can recover from it, in the
  `_rejected_result` of the class that owns the endpoint when the caller has to see it
  ([`workflows/handle-an-api-error.md`](./workflows/handle-an-api-error.md)).
- A pure helper with no I/O (a conversion, a name builder): `utilities.py`, or the topic module when only that
  topic uses it (as `name_instrument` in `market_data.py`).
- A type alias or a fixed set of choices: `utilities.py`.
- An exception: `exceptions.py`, under the base it belongs to (`RequestError`, `SubaccountError`).

## Direction of dependencies

- Each class imports only the class it inherits, plus `utilities.py` and `exceptions.py`. `authentication.py` also
  imports `signing.py`.
- `utilities.py`, `exceptions.py` and `signing.py` import nothing from the package.
- Nothing in the package imports from `tests/` or `dev_scripts/`.

A new module, a new class in the chain or a new top-level folder needs Antonio's yes first (rule 7).
