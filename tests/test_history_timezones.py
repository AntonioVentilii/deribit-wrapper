"""Defaults that mean "now", for callers in any timezone."""

import time

import pandas as pd
import pytest

from deribit_wrapper.market_data import MarketData


@pytest.fixture(name="set_timezone")
def set_and_restore_timezone(monkeypatch):
    def set_timezone(name):
        monkeypatch.setenv("TZ", name)
        time.tzset()

    yield set_timezone
    monkeypatch.undo()
    time.tzset()


def in_every_timezone(test):
    test = pytest.mark.parametrize(
        "timezone", ["America/New_York", "Europe/Rome", "UTC"]
    )(test)
    return pytest.mark.skipif(
        not hasattr(time, "tzset"), reason="this platform cannot change its timezone"
    )(test)


@in_every_timezone
def test_history_ends_now_in_every_timezone(mocker, set_timezone, timezone):
    set_timezone(timezone)
    client = MarketData(env="test", client_id="id", client_secret="secret")
    request = mocker.patch.object(client, "_request", return_value={})
    client.get_market_data_history("BTC-PERPETUAL")
    end = request.call_args.args[1]["end_timestamp"]
    assert end == pytest.approx(time.time() * 1000, abs=60_000)


@in_every_timezone
def test_first_future_counts_from_now_in_every_timezone(mocker, set_timezone, timezone):
    set_timezone(timezone)
    client = MarketData(env="test", client_id="id", client_secret="secret")
    hour = 3_600_000
    now = time.time() * 1000
    futures = pd.DataFrame(
        {
            "instrument_name": ["INSIDE-MARGIN", "PAST-MARGIN", "LATER"],
            "quote_currency": "USD",
            "is_active": True,
            # the margin is 25 hours, and the timezones above are an hour or more off UTC
            "expiration_timestamp": [now + h * hour for h in (24.5, 25.5, 200)],
        }
    )
    mocker.patch.object(client, "get_future_instruments", return_value=futures)
    assert client.get_first_future("BTC") == "PAST-MARGIN"
