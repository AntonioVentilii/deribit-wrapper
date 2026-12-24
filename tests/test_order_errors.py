"""What an order returns when Deribit rejects it."""

import pytest


def reject_requests(mocker, client, error):
    """Make the venue answer every request with `error`, below `_request`."""
    session = mocker.MagicMock()
    session.post.return_value.json.return_value = {"error": error}
    client._http_session = session
    mocker.patch.object(
        type(client),
        "access_token",
        new_callable=mocker.PropertyMock,
        return_value="token",
    )
    mocker.patch.object(client, "check_min_trade_amount", return_value=True)
    return session.post


NOT_ENOUGH_FUNDS = {"code": 10009, "message": "not_enough_funds"}


@pytest.mark.parametrize(
    "error",
    [
        NOT_ENOUGH_FUNDS,
        {
            "code": -32602,
            "message": "Invalid params",
            "data": {"param": "amount", "reason": "wrong size"},
        },
        {
            "code": 13009,
            "message": "unauthorized",
            "data": {"reason": "scope_exceeded"},
        },
    ],
)
@pytest.mark.parametrize("amount", [1, -1])
def test_rejected_order_returns_the_venue_error(mocker, live_trading, error, amount):
    post = reject_requests(mocker, live_trading, error)
    ret = live_trading.order("BTC-PERPETUAL", amount)
    assert ret == {"error": error["message"], **error}
    assert post.call_count == 1


def test_rejected_order_is_not_sent_again_as_reduce_only(mocker, live_trading):
    post = reject_requests(mocker, live_trading, NOT_ENOUGH_FUNDS)
    live_trading.market_order("BTC-PERPETUAL", 1)
    assert post.call_count == 1
    assert '"reduce_only": false' in post.call_args.kwargs["data"]


def test_reduce_only_reaches_the_venue_when_asked(mocker, live_trading):
    post = reject_requests(mocker, live_trading, NOT_ENOUGH_FUNDS)
    live_trading.market_order("BTC-PERPETUAL", 1, reduce_only=True)
    assert '"reduce_only": true' in post.call_args.kwargs["data"]


def test_bulk_order_reports_each_rejection_and_goes_on(mocker, live_trading):
    post = reject_requests(mocker, live_trading, NOT_ENOUGH_FUNDS)
    post.return_value.json.side_effect = [
        {"error": NOT_ENOUGH_FUNDS},
        {"result": {"order": {"order_id": "1"}}},
    ]
    ret = live_trading.bulk_order([("BTC-PERPETUAL", 1), ("ETH-PERPETUAL", 1)])
    assert [r.get("code") for r in ret] == [10009, None]
    assert ret[1] == {"order": {"order_id": "1"}}


def test_rejected_read_still_returns_an_empty_result(mocker, live_trading):
    reject_requests(mocker, live_trading, {"code": 10020, "message": "not_found"})
    assert live_trading._request("/private/get_order_state", {}) == {}


@pytest.mark.parametrize("limit", [None, 42000.0])
def test_rejected_close_returns_the_venue_error(mocker, live_trading, limit):
    error = {"code": 11094, "message": "internal_server_error"}
    reject_requests(mocker, live_trading, error)
    ret = live_trading.close_position("BTC-PERPETUAL", limit=limit)
    assert ret == {"error": "internal_server_error", **error}
