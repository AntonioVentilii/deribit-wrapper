# Testing

## Where and how

- Tests live in [`tests/`](../../tests/), organized by package module (`test_<module>.py`; authentication has a
  second file, `test_signature_auth.py`, for the signature and private key paths), and run with `pytest`
  (with `pytest-mock`'s `mocker`). Plain test functions with fixtures; a few older ones are `unittest`
  classes.
- A test that needs a client builds it on the test venue with dummy credentials, in a fixture at the top of the
  file:
  [`tests/test_trading.py:9-28`](../../tests/test_trading.py#L9-L28) (a simulated and a live client).
- **No unit test touches the network.** Mock at the `_request` boundary and assert on the paths and payloads it
  was called with: [`record_requests`, `tests/test_trading.py:31`](../../tests/test_trading.py#L31) and the helpers
  in [`reusability.md`](./reusability.md#test-helpers). Methods built on other methods are tested by patching the
  lower method (`mocker.patch.object(client, "get_instruments", return_value=df)`).
- Anything that sleeps is patched: `mocker.patch("time.sleep")`
  ([`tests/test_authentication.py:223`](../../tests/test_authentication.py#L223)).
- Simulated mode is tested by asserting that no request was recorded, and that the result has the live shape.
- Tests that depend on the machine are pinned: month names are rendered under the C locale
  ([`tests/test_market_data.py:15-21`](../../tests/test_market_data.py#L15-L21)).
- Prefer the public methods. Call a private helper only when it is the unit under test, as the request layer and
  the order path are ([`tests/test_trading.py:47`](../../tests/test_trading.py#L47)).

## Live tests

A few authentication tests call the real **test** venue
([`tests/test_authentication.py:172-195`](../../tests/test_authentication.py#L172-L195)). They are skipped unless
`TEST_CLIENT_ID` and `TEST_CLIENT_SECRET` are set, from the environment or a local `.env` (gitignored, read with
`python-dotenv`). CI sets them from secrets in the `test` job. Never put production credentials there, and never
write a live test that places an order or calls a private endpoint that changes state.

## Commands

```bash
make test                                   # the whole suite with coverage, as CI runs it
pytest tests/test_trading.py                # one file
pytest tests/test_trading.py -k simulated   # tests whose name matches
```

Coverage is reported, not gated.

## Known debt

- `record_requests` is copied in [`tests/test_trading.py:31`](../../tests/test_trading.py#L31) and
  [`tests/test_account_management.py:22`](../../tests/test_account_management.py#L22), and
  `make_request_mock` does the same job; they belong in one shared helper.
- [`tests/conftest.py`](../../tests/conftest.py) reads `client_id` and `client_secret` that no test imports.
