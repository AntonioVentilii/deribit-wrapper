# Testing

## Where and how

- Tests live in [`tests/`](../../tests/), organized by package module (`test_<module>.py`), with a file of its own
  for a concern that cuts across one: signatures, retries, order errors, timezones. They run with `pytest` (with
  `pytest-mock`'s `mocker`). Plain test functions with fixtures; a few older ones are `unittest` classes.
- A test that needs a client builds it on the test venue with dummy credentials, in a fixture at the top of the
  file, or in [`conftest.py`](../../tests/conftest.py) when two files use it.
- **No unit test touches the network.** Mock at the `_request` boundary with the stand-ins of
  [`tests/helpers.py`](../../tests/helpers.py) and assert on the paths and payloads it was called with. Methods built
  on other methods are tested by patching the lower method
  (`mocker.patch.object(client, "get_instruments", return_value=df)`).
- **The request layer itself is tested one level below**, at the HTTP session, so that the real `_request` runs: a test
  that replaces `_request` cannot see a retry that calls it again
  ([`tests/test_retries.py`](../../tests/test_retries.py)).
- Anything that sleeps is patched ([`tests/test_retries.py`](../../tests/test_retries.py)).
- Simulated mode is tested by asserting that no request was recorded, and that the result has the live shape.
- Tests that depend on the machine are pinned: month names are rendered under the C locale
  ([`tests/test_market_data.py`](../../tests/test_market_data.py)), and a test that changes the timezone restores it.
- Prefer the public methods. Call a private helper only when it is the unit under test, as the request layer and
  the order path are.

## Live tests

A few authentication tests call the real **test** venue
(`TestDeribitIntegration` in [`tests/test_authentication.py`](../../tests/test_authentication.py)). They are skipped unless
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
