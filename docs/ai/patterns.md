# Patterns

The patterns the code really uses, each with an example, and the anti-patterns found in it. Follow the first
list; never copy the second, and remove an anti-pattern only in a pull request of its own (rule 2).

## Endpoints

- **Endpoint paths are private class constants**, name-mangled, grouped at the top of the class that owns the
  topic: [`market_data.py:67`](../../deribit_wrapper/market_data.py#L67),
  [`account_management.py:42`](../../deribit_wrapper/account_management.py#L42),
  [`trading.py:26`](../../deribit_wrapper/trading.py#L26). A path is written once, there.
- **One method per endpoint**, named after what it returns (`get_ticker`, `list_api_keys`), with a one-line
  docstring: [`market_data.py:398`](../../deribit_wrapper/market_data.py#L398). Methods that derive a value from
  another call build on it instead of calling the endpoint again:
  [`get_base_currency`, `market_data.py:226`](../../deribit_wrapper/market_data.py#L226).
- **Optional parameters go in the payload only when given**:
  [`account_management.py:145-147`](../../deribit_wrapper/account_management.py#L145-L147).
- **Tabular collections come back as `pandas.DataFrame`, single objects as `dict`**:
  [`list_api_keys`, `account_management.py:125`](../../deribit_wrapper/account_management.py#L125) against
  [`get_instrument`, `market_data.py:218`](../../deribit_wrapper/market_data.py#L218). A few methods return the raw
  list on purpose, with the type saying so (`get_currencies` returns `list[dict]`, `get_subaccounts_with_portfolio`
  `list[dict]`), and others build their `DataFrame` on it (`currencies`). A caller who wants names only
  asks with `as_list=True`, typed with `@overload` so the return type follows the flag:
  [`market_data.py:153-191`](../../deribit_wrapper/market_data.py#L153-L191).
- **Fan-out over currencies**: `currency=None` means every currency of the venue (`self.currencies`), a string means
  one; one request per currency, the frames joined once with `pd.concat` (never per iteration):
  [`account_management.py:92-101`](../../deribit_wrapper/account_management.py#L92-L101).
- **Pagination with `continuation`** until the API returns `None`:
  [`account_management.py:393-402`](../../deribit_wrapper/account_management.py#L393-L402).

## The request layer

- **Every HTTP call goes through `Authentication._request`**
  ([`authentication.py:145`](../../deribit_wrapper/authentication.py#L145)): it builds the JSON-RPC envelope, adds
  the bearer token when the path starts with `/private`, sends with the configured timeout over one reused
  `requests.Session` ([`authentication.py:128-137`](../../deribit_wrapper/authentication.py#L128-L137)), and returns
  the `result`. A scalar result is wrapped as `{"result": value}`.
- **API errors are handled in one place**, by code, in `_handle_error`
  ([`authentication.py:189`](../../deribit_wrapper/authentication.py#L189)): rate limits wait and retry, an invalid
  token is renewed, an unavailable venue and a settlement in progress are retried within a budget, and any other
  code is logged and the call returns `{}`. Read
  [`workflows/handle-an-api-error.md`](./workflows/handle-an-api-error.md) before changing it.
- **Tokens are fetched lazily and renewed a minute before they expire**
  ([`authentication.py:325-342`](../../deribit_wrapper/authentication.py#L325-L342)), with the refresh token when there
  is one.
- **Tunables are module constants with a per-client attribute** that overrides them, validated where they are used,
  not where they are set: [`authentication.py:28-35`](../../deribit_wrapper/authentication.py#L28-L35),
  [`authentication.py:71-73`](../../deribit_wrapper/authentication.py#L71-L73),
  [`authentication.py:252-278`](../../deribit_wrapper/authentication.py#L252-L278).

## Simulated mode

Every state-changing trading call checks `self.simulated` before any private request and returns a local result
marked with `SIMULATION_INFO` ([`trading.py:20`](../../deribit_wrapper/trading.py#L20)), in the same shape as the
live answer (the same keys per currency):
[`close_position`, `trading.py:294-307`](../../deribit_wrapper/trading.py#L294-L307),
[`cancel_orders`, `trading.py:352-360`](../../deribit_wrapper/trading.py#L352-L360). Argument checks and public
reads may come first: a simulated order looks up the instrument's kind and price
([`trading.py:224-235`](../../deribit_wrapper/trading.py#L224-L235)), a simulated cancellation the currency list
that the live path also reads, and the comment says so where it happens
([`trading.py:354-356`](../../deribit_wrapper/trading.py#L354-L356)).

## Errors, warnings, logging

- **Typed exceptions** from [`exceptions.py`](../../deribit_wrapper/exceptions.py), raised with a message that names
  the value: [`market_data.py:415`](../../deribit_wrapper/market_data.py#L415). Bad arguments raise `ValueError`
  before any request: [`market_data.py:132-133`](../../deribit_wrapper/market_data.py#L132-L133).
- **A misconfiguration the caller can live with is a `DeribitClientWarning`**, not an error:
  [`authentication.py:119-126`](../../deribit_wrapper/authentication.py#L119-L126).
- **Logging through the module logger** (`logger = logging.getLogger(__name__)`) with `%s` arguments, never
  `print` and never f-strings in the call: [`authentication.py:285-290`](../../deribit_wrapper/authentication.py#L285-L290).
  The package installs a `NullHandler` and stays silent until the application configures logging
  ([`__init__.py:7-10`](../../deribit_wrapper/__init__.py#L7-L10)).
- **Credentials never reach a log line**: log the endpoint path, never the params
  ([`authentication.py:184-188`](../../deribit_wrapper/authentication.py#L184-L188)).

## Style

- `ruff format` defaults (88 columns, double quotes); pylint allows 120 for what the formatter cannot wrap.
- A one-line imperative docstring on every public module, class and function (pydocstyle checks it):
  [`base.py:12`](../../deribit_wrapper/base.py#L12).
- Type hints on every signature; mypy runs with no suppression anywhere.
- Comments say why: [`trading.py:303-304`](../../deribit_wrapper/trading.py#L303-L304).

## Anti-patterns

Found in the code today. Do not copy them; each one is fixed in a pull request of its own.

1. **One-use variables** that only hold a value to return it on the next line (rule 16):
   [`market_data.py:222-224`](../../deribit_wrapper/market_data.py#L222-L224),
   [`account_management.py:128-130`](../../deribit_wrapper/account_management.py#L128-L130), and most endpoint
   methods.
2. **The "one value or a list" argument normalised by hand** in every method that takes one (rule 5):
   [`market_data.py:137`](../../deribit_wrapper/market_data.py#L137),
   [`account_management.py:94-95`](../../deribit_wrapper/account_management.py#L94-L95),
   [`trading.py:358-359`](../../deribit_wrapper/trading.py#L358-L359) and more.
3. **The progress bar prefix built three times**:
   [`market_data.py:479-483`](../../deribit_wrapper/market_data.py#L479-L483),
   [`trading.py:95-99`](../../deribit_wrapper/trading.py#L95-L99),
   [`trading.py:110-112`](../../deribit_wrapper/trading.py#L110-L112).
4. **Constructor arguments repeated down the class chain**, in two different orders (`env` first in
   [`authentication.py:47`](../../deribit_wrapper/authentication.py#L47), `client_id` first in
   [`account_management.py:61`](../../deribit_wrapper/account_management.py#L61)): a new argument has to be added
   in five places.
5. **API error codes as bare numbers** (rule 5): [`authentication.py:197-213`](../../deribit_wrapper/authentication.py#L197-L213),
   [`account_management.py:226`](../../deribit_wrapper/account_management.py#L226),
   [`trading.py:180`](../../deribit_wrapper/trading.py#L180).
6. **Error checks on the result of `_request`** (`r.get("code")`): the request layer has already turned an error
   into a retry or `{}`, so these branches never run:
   [`account_management.py:223-238`](../../deribit_wrapper/account_management.py#L223-L238),
   [`account_management.py:249-284`](../../deribit_wrapper/account_management.py#L249-L284). Do not add another.
7. **`inplace=True` in pandas**, deprecated by pandas 3.1 (the test run warns):
   [`market_data.py:148`](../../deribit_wrapper/market_data.py#L148),
   [`account_management.py:406`](../../deribit_wrapper/account_management.py#L406),
   [`trading.py:152`](../../deribit_wrapper/trading.py#L152) and more.
8. **Python 2 and old typing leftovers**: `from __future__ import absolute_import` in most modules, and
   `Optional[X]` mixed with `X | None` in the same signature
   ([`core.py:20-24`](../../deribit_wrapper/core.py#L20-L24)). New code writes `X | None`.
9. **A demo under `if __name__ == "__main__"`** that prints: [`core.py:41-44`](../../deribit_wrapper/core.py#L41-L44).
10. **Boolean flags that switch what a function does** (rule 9): `as_list`, `give_results`, `with_portfolio`,
    `wait_if_over_limit`, `include_order_data`. The public ones are API and stay; do not add new ones.
