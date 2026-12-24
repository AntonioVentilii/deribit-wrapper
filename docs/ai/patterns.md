# Patterns

The patterns the code really uses, each with an example, and the anti-patterns found in it. Follow the first
list; never copy the second, and remove an anti-pattern only in a pull request of its own (rule 2). Examples name
the function, not the line, so that they stay true when the file changes.

## Endpoints

- **Endpoint paths are private class constants**, name-mangled, grouped at the top of the class that owns the topic
  (`MarketData` in [`market_data.py`](../../deribit_wrapper/market_data.py), `Trading` in
  [`trading.py`](../../deribit_wrapper/trading.py)). A path is written once, there.
- **One method per endpoint**, named after what it returns (`get_ticker`, `list_api_keys`), with a one-line
  docstring, returning the result straight. Methods that derive a value from another call build on it instead of
  calling the endpoint again (`get_base_currency` on `get_instrument`).
- **Optional parameters go in the payload only when given** (`create_api_key` in
  [`account_management.py`](../../deribit_wrapper/account_management.py)).
- **Tabular collections come back as `pandas.DataFrame`, single objects as `dict`** (`list_api_keys` against
  `get_instrument`). A few methods return the raw list on purpose, with the type saying so (`get_currencies`,
  `get_subaccounts_with_portfolio`), and others build their `DataFrame` on it. A caller who wants names only asks
  `get_instruments` with `as_list=True`, typed with `@overload` so the return type follows the flag.
- **One value or many**: an argument that takes both goes through `to_list`, and one where `None` means every
  currency of the venue goes through `MarketData._currencies_or_all`.
- **Fan-out over currencies**: one request per currency, each with its own parameters
  (`{**params, "currency": c}`), the frames joined once with `pd.concat`, never per iteration (`get_positions`).
- **Pagination with `continuation`** until the API returns `None` (`get_transaction_log`).
- **A long loop runs behind `MarketData._progress`**, which labels the progress bar with the client's description
  (`get_market_data`, `get_orders`).

## The request layer

All of it is in [`authentication.py`](../../deribit_wrapper/authentication.py).

- **Every call goes through `Authentication._request`.** `_post` builds the JSON-RPC envelope, adds the bearer token
  when the path starts with `/private`, and sends with the configured timeout over one reused `requests.Session`.
  `_request` returns the `result`; a scalar result is wrapped as `{"result": value}`.
- **API errors are handled in one place.** `_can_retry` decides by code: a rate limit, an unavailable venue and a
  settlement are waited out, an invalid token is renewed. The failures of the whole call are counted by code, so each
  kind of retry stops after its budget.
- **An error that is not retried is logged, and `_rejected_result` decides what the caller gets**: `{}`, or Deribit's
  `code` and `message` for an order or a close (`Trading._rejected_result`). Read
  [`workflows/handle-an-api-error.md`](./workflows/handle-an-api-error.md) before changing it.
- **Tokens are fetched lazily and renewed a minute before they expire** (`access_token`, `is_token_expired`), with the
  refresh token when there is one, and with the credentials when it is refused (`get_new_token`).
- **Tokens belong to one account on one venue.** `set_credentials` and a change of `env` drop them (`_drop_tokens`); a
  subclass that keeps something of the venue drops it in `_on_env_change`.
- **Error codes and tunables are named module constants.** Some have a per-client attribute that overrides them,
  validated where it is used, not where it is set (`REQUEST_TIMEOUT_SECONDS`, `_validated_timeout`, `_retry_budget`).
- **Signatures are functions without state** in [`signing.py`](../../deribit_wrapper/signing.py); `Authentication`
  chooses the method and keeps the loaded key.

## Simulated mode

Every state-changing trading call checks `self.simulated` before any private request and returns a local result
marked with `SIMULATION_INFO`, in the same shape as the live answer (the same keys per currency): `close_position`
and `cancel_orders` in [`trading.py`](../../deribit_wrapper/trading.py). Argument checks and public reads may come
first: a simulated order looks up the instrument's minimum, kind and price, a simulated cancellation the currency list
that the live path also reads, and a comment says so where it happens.

An order below the instrument's minimum is refused before it is sent, live or simulated (`_too_small`).

## Errors, warnings, logging

- **Typed exceptions** from [`exceptions.py`](../../deribit_wrapper/exceptions.py), raised with a message that names
  the value (`last_price`). Bad arguments raise `ValueError` before any request (`get_market_book`).
- **A misconfiguration the caller can live with is a `DeribitClientWarning`**, not an error (`set_credentials`).
- **Logging through the module logger** (`logger = logging.getLogger(__name__)`) with `%s` arguments, never `print`
  and never f-strings in the call. The package installs a `NullHandler` and stays silent until the application
  configures logging ([`__init__.py`](../../deribit_wrapper/__init__.py)).
- **Credentials never reach a log line**: log the endpoint path, never the params. The functions that log a request
  do not receive them (`_log_rejection`).

## Style

- `ruff format` defaults (88 columns, double quotes); 120 is the limit for what the formatter cannot wrap.
- A one-line imperative docstring on every public module, class and function (pydocstyle checks it).
- Type hints on every signature, written as `X | None` and `list[X]`; an object of the API is a `JsonDict`. mypy runs
  strict, with no suppression anywhere.
- pandas calls return a new frame, never `inplace=True`.
- Comments say why (`close_position`, on the missing price of a simulated market close).

## Anti-patterns

Found in the code today. Do not copy them. Each one needs Antonio's yes before it goes, because it changes what a
caller sees or removes something ([`governance.md`](./governance.md#what-an-agent-must-ask-about-first)).

1. **Error checks that never run**: `change_subaccount_name`, `remove_subaccount` and `_change_margin_model` in
   [`account_management.py`](../../deribit_wrapper/account_management.py) look for an error code in the result, but
   `_request` has already turned the error into `{}`, so their typed exceptions are never raised. They need their
   own `_rejected_result`, as the orders have.
2. **Constructor arguments repeated down the class chain**, in two orders (`env` first in `Authentication`,
   `MarketData` and `DeribitClient`, `client_id` first in `AccountManagement` and `Trading`): a new argument has to be
   added in five places.
3. **A demo under `if __name__ == "__main__"`** that prints, in [`core.py`](../../deribit_wrapper/core.py).
4. **Boolean flags that switch what a function does** (rule 9): `as_list`, `wait_if_over_limit`,
   `include_order_data`. They are public API and stay; do not add new ones.
5. **Files over 300 lines**: the four topic modules and three test files. Their caps are in
   [`check-file-length.sh`](../../.github/scripts/check-file-length.sh) and only go down.
