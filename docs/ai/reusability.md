# Reusability catalog

Everything shared that already exists. Search here and in the code before writing a helper, a type, a constant
or an exception (rule 4); add a line here in the same pull request when you add one.

## Helpers ([`utilities.py`](../../deribit_wrapper/utilities.py))

| Name | What it does |
| ---- | ------------ |
| `from_ts_to_dt(timestamp, milliseconds=True)` | Epoch timestamp (ms by default) to a naive UTC `datetime`, clamped to what pandas can hold. |
| `from_dt_to_ts(date, milliseconds=True)` | `datetime` or date string to an epoch timestamp (ms by default); naive inputs are UTC. |
| `seconds_to_hms(seconds)` | A duration as `'Xh MMm SSs'`, for log lines. |
| `flatten_dict(d, parent_key="", sep="_")` | A nested dict flattened, keys joined by `sep`. |
| `create_multilevel_df(data)` | Nested dicts to a `DataFrame` with `MultiIndex` columns. |

## Instrument names ([`market_data.py`](../../deribit_wrapper/market_data.py))

| Name | What it does |
| ---- | ------------ |
| `name_instrument(currency, expiry, strike=None, opt_type=None)` | A Deribit instrument name; a future without strike and type. |
| `name_option(currency, expiry, strike, opt_type)` | An option name, e.g. `BTC-29MAR24-50000-C`. |
| `name_future(currency, expiry)` | A future name, e.g. `BTC-29MAR24`. |

## Types, choices and defaults ([`utilities.py`](../../deribit_wrapper/utilities.py))

| Name | What it is |
| ---- | ---------- |
| `ParamsType` | A request payload (`MutableMapping[str, Any]`). |
| `MarketOrderType`, `LimitOrderType`, `OrdersType` | `(instrument, amount)`, `(instrument, amount, limit)`, and a list of either. |
| `DatetimeType`, `StrikeType` | What a date or a strike argument accepts. |
| `ScopeType` and `SCOPES` | Token scope levels, as a `Literal` and as the list derived from it. |
| `MarginModelType` and `MARGIN_MODELS` | Margin models, as a `Literal` and as the list derived from it. |
| `DEFAULT_START`, `DEFAULT_END` | The default period of history calls (`"2000-01-01"` to `"now"`). |

## Constants

| Name | Where | What it is |
| ---- | ----- | ---------- |
| `UNAVAILABLE_MAX_ATTEMPTS`, `UNAVAILABLE_WAIT_SECONDS` | [`authentication.py`](../../deribit_wrapper/authentication.py) | Retry budget when the venue is temporarily unavailable; per client: `unavailable_max_attempts`, `unavailable_wait_seconds`. |
| `REQUEST_TIMEOUT_SECONDS` | [`authentication.py`](../../deribit_wrapper/authentication.py) | HTTP timeout; per client: `request_timeout`. |
| `SIMULATION_INFO` | [`trading.py`](../../deribit_wrapper/trading.py) | The marker on every simulated trading result. |

## Methods other methods build on

| Method | Class | What it gives |
| ------ | ----- | ------------- |
| `_request(uri, params)` | `Authentication` | The one way to call the API ([`patterns.md`](./patterns.md#the-request-layer)). |
| `access_token` | `Authentication` | A valid token, renewed when needed. |
| `currencies` | `MarketData` | The sorted currency codes of the venue: the default for every `currency=None`. |
| `get_instrument(instrument)` and `get_base_currency`, `get_kind`, `get_min_trade_amount`, `get_expiry_timestamp`, `get_expiry_date` | `MarketData` | One instrument's definition, and single fields of it. |
| `get_instruments(currencies, kind, as_list)`, `get_future_instruments`, `get_option_instruments` | `MarketData` | Active and expired instruments, deduplicated and sorted. |
| `last_price(asset)`, `mid_price(asset)` | `MarketData` | A price with its fallbacks (mark price); `PriceUnavailableError` when there is none. |
| `get_transaction_log(start, end, currency, query)` | `AccountManagement` | The paginated log; `get_delivery_log`, `get_flow_history` and `Trading.get_trade_history` filter it. |
| `instrument_margins(instrument, amount, price)` | `Trading` | Buy and sell margins; `instrument_margin`, `instrument_buy_margin`, `instrument_sell_margin` pick one. |

## Exceptions and warnings ([`exceptions.py`](../../deribit_wrapper/exceptions.py))

| Name | Base | Raised when |
| ---- | ---- | ----------- |
| `DeribitClientWarning` | `Warning` | The client is misconfigured but usable (no credentials: public calls only). |
| `RequestError` | `Exception` | A request failed or its answer is malformed. |
| `ServiceUnavailable` | `RequestError` | The venue stays unavailable after the retry budget. |
| `InvalidParameterForRequest` | `RequestError` | The API rejects a parameter. |
| `InvalidMarginModelError` | `Exception` | An unsupported margin model is asked for. |
| `WaitRequiredError` | `Exception` | The API asks to wait before retrying. |
| `PriceUnavailableError` | `Exception` | An instrument has no price. |
| `SubaccountError` | `Exception` | A subaccount operation fails. |
| `SubaccountNameAlreadyTaken`, `SubaccountNameWrongFormat`, `SubaccountNotRemovable`, `SubaccountAlreadyRemoved` | `SubaccountError` | The specific subaccount failures. |

## Test helpers

| Name | Where | What it does |
| ---- | ----- | ------------ |
| `make_request_mock(mocker, market_data, responses)` | [`tests/test_market_data.py:29`](../../tests/test_market_data.py#L29) | Patches `_request` to answer by path from a dict, recording the calls. |
| `record_requests(mocker, client, response=None)` | [`tests/test_trading.py:31`](../../tests/test_trading.py#L31), [`tests/test_account_management.py:22`](../../tests/test_account_management.py#L22) | Patches `_request` to record `(uri, params)` and answer with `response` (a value or a function). Two copies today ([`testing.md`](./testing.md)). |
| `_write_key(tmp_path, key, password=None)` | [`tests/test_signature_auth.py:242`](../../tests/test_signature_auth.py#L242) | Writes a private key as a PEM file for the asymmetric auth tests. |

## CI building blocks

| Name | What it does |
| ---- | ------------ |
| [`.github/actions/prepare`](../../.github/actions/prepare/action.yml) | Sets up Python and installs both requirements files. |
| [`.github/actions/needs_success`](../../.github/actions/needs_success/action.yaml) | Fails a summary job unless every job it needs succeeded. |
