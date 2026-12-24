"""What happens to an order whose amount is below its instrument's minimum."""

import pytest

from deribit_wrapper.trading import Trading

BUY = "/private/buy"


@pytest.fixture
def venue(mocker, live_trading):
    """Answer every request with a minimum of 10; return the client and its orders."""
    orders = []

    def answer(uri, params):
        if uri == "/public/get_instrument":
            return {"min_trade_amount": 10.0}
        orders.append((uri, params["instrument_name"], params["amount"]))
        return {"order": {"order_id": "1"}}

    mocker.patch.object(live_trading, "_request", side_effect=answer)
    return live_trading, orders


@pytest.mark.parametrize("amount", [5, -5])
def test_order_below_the_minimum_is_not_sent(venue, amount):
    client, orders = venue
    ret = client.order("BTC-PERPETUAL", amount)
    assert ret == {
        "error": f"Amount {amount} is below the minimum of 10.0 for BTC-PERPETUAL."
    }
    assert orders == []


@pytest.mark.parametrize("amount", [10, 20, 9.999999999999998])
def test_order_at_the_minimum_is_sent(venue, amount):
    client, orders = venue
    assert "error" not in client.order("BTC-PERPETUAL", amount)
    assert orders == [(BUY, "BTC-PERPETUAL", amount)]


def test_zero_amount_is_still_no_order(venue):
    client, orders = venue
    assert client.order("BTC-PERPETUAL", 0) == {}
    assert orders == []


def test_bulk_order_sends_only_the_orders_that_reach_the_minimum(venue):
    client, orders = venue
    ret = client.bulk_order([("BTC-PERPETUAL", 5), ("ETH-PERPETUAL", 10)])
    assert ["error" in result for result in ret] == [True, False]
    assert orders == [(BUY, "ETH-PERPETUAL", 10)]


def test_an_unknown_minimum_leaves_the_decision_to_the_venue(mocker, live_trading):
    request = mocker.patch.object(live_trading, "_request", return_value={})
    live_trading.order("BTC-PERPETUAL", 5)
    assert request.call_args.args[0] == BUY


def test_simulation_refuses_a_small_amount_too(mocker):
    client = Trading(env="test", client_id="id", client_secret="secret", simulated=True)
    mocker.patch.object(client, "_request", return_value={"min_trade_amount": 10.0})
    assert "below the minimum" in client.order("BTC-PERPETUAL", 5)["error"]
