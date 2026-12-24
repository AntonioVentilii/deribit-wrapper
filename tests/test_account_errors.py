"""What the account methods raise when Deribit rejects them, from the HTTP answer up."""

import pytest

from deribit_wrapper.exceptions import (
    InvalidMarginModelError,
    InvalidParameterForRequest,
    RequestError,
    SubaccountAlreadyRemoved,
    SubaccountError,
    SubaccountNameAlreadyTaken,
    SubaccountNameWrongFormat,
    SubaccountNotRemovable,
    WaitRequiredError,
)

from .test_order_errors import reject_requests


@pytest.mark.parametrize(
    "error, expected",
    [
        ({"code": 12002, "data": "already_taken"}, SubaccountNameAlreadyTaken),
        ({"code": 12002, "data": "wrong_format"}, SubaccountNameWrongFormat),
        ({"code": 12002, "data": {"reason": "other"}}, SubaccountError),
        ({"code": 10020, "message": "not_found"}, SubaccountError),
    ],
)
def test_rejected_rename_raises(mocker, live_trading, error, expected):
    reject_requests(mocker, live_trading, error)
    with pytest.raises(SubaccountError) as excinfo:
        live_trading.change_subaccount_name(1, "name")
    assert excinfo.type is expected


@pytest.mark.parametrize(
    "error, expected",
    [
        ({"code": 12006, "data": {"wait": 30}}, WaitRequiredError),
        ({"code": 12007, "data": {"reason": "has_balance"}}, SubaccountNotRemovable),
        (
            {"code": 13009, "data": {"reason": "already_removed"}},
            SubaccountAlreadyRemoved,
        ),
        ({"code": 13009, "data": {"reason": "scope_exceeded"}}, SubaccountError),
        ({"code": 10020, "message": "not_found"}, SubaccountError),
    ],
)
def test_rejected_removal_raises(mocker, live_trading, error, expected):
    reject_requests(mocker, live_trading, error)
    with pytest.raises((SubaccountError, WaitRequiredError)) as excinfo:
        live_trading.remove_subaccount(4)
    assert excinfo.type is expected


def test_removal_rejected_again_after_the_wait_raises(mocker, live_trading):
    post = reject_requests(mocker, live_trading, {"code": 12006, "data": {"wait": 30}})
    sleep = mocker.patch("time.sleep")
    with pytest.raises(WaitRequiredError):
        live_trading.remove_subaccount(4, wait_if_over_limit=True)
    sleep.assert_called_once_with(30)
    assert post.call_count == 2


@pytest.mark.parametrize(
    "error, expected",
    [
        (
            {"code": -32602, "data": {"param": "margin_model", "reason": "unknown"}},
            InvalidMarginModelError,
        ),
        (
            {"code": -32602, "data": {"param": "user_id", "reason": "unknown"}},
            InvalidParameterForRequest,
        ),
        (
            {
                "code": 14060,
                "message": "neg_equity_not_allowed",
                "data": {"currency": "BTC"},
            },
            RequestError,
        ),
    ],
)
def test_rejected_margin_model_raises(mocker, live_trading, error, expected):
    reject_requests(mocker, live_trading, error)
    with pytest.raises((RequestError, InvalidMarginModelError)) as excinfo:
        live_trading.change_margin_model("cross_pm")
    assert excinfo.type is expected
