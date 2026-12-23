"""The default end of a price history, for callers in any timezone."""

import time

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


@pytest.mark.skipif(
    not hasattr(time, "tzset"), reason="this platform cannot change its timezone"
)
@pytest.mark.parametrize("timezone", ["America/New_York", "Europe/Rome", "UTC"])
def test_history_ends_now_in_every_timezone(mocker, set_timezone, timezone):
    set_timezone(timezone)
    client = MarketData(env="test", client_id="id", client_secret="secret")
    request = mocker.patch.object(client, "_request", return_value={})
    client.get_market_data_history("BTC-PERPETUAL")
    end = request.call_args.args[1]["end_timestamp"]
    assert end == pytest.approx(time.time() * 1000, abs=60_000)
