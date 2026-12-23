"""How often a failed request is sent again, counted at the HTTP session."""

import pytest

from deribit_wrapper.authentication import (
    RATE_LIMIT_MAX_ATTEMPTS,
    SETTLEMENT_MAX_ATTEMPTS,
    TOKEN_MAX_ATTEMPTS,
    Authentication,
)
from deribit_wrapper.exceptions import RequestError, ServiceUnavailable

URI = "/private/get_positions"
OK = {"result": {"ok": True}}
TOO_MANY = {"error": {"code": 10028, "data": {"wait": 7}}}
SETTLEMENT = {"error": {"code": 10041}}
UNAVAILABLE = {"error": {"code": 13028}}
INVALID_TOKEN = {"error": {"code": 13009, "data": {"reason": "invalid_token"}}}


@pytest.fixture(name="auth")
def auth_with_token(mocker):
    auth = Authentication(env="test", client_id="id", client_secret="secret")
    mocker.patch.object(
        Authentication,
        "access_token",
        new_callable=mocker.PropertyMock,
        return_value="token",
    )
    return auth


@pytest.fixture(name="sleep")
def no_waiting(mocker):
    return mocker.patch("deribit_wrapper.authentication.time.sleep")


def answer(mocker, auth, answers):
    """Make the venue give these answers in turn, or always the same one."""
    session = mocker.MagicMock()
    session.post.return_value.json.configure_mock(
        **{"side_effect" if isinstance(answers, list) else "return_value": answers}
    )
    auth._http_session = session
    return session.post


@pytest.mark.parametrize(
    "failure, waited", [(TOO_MANY, 7), (SETTLEMENT, 1), (UNAVAILABLE, 60)]
)
def test_a_passing_failure_is_retried(mocker, auth, sleep, failure, waited):
    post = answer(mocker, auth, [failure, failure, OK])
    assert auth._request(URI, {}) == {"ok": True}
    assert post.call_count == 3
    assert [call.args[0] for call in sleep.call_args_list] == [waited, waited]


@pytest.mark.parametrize(
    "failure, budget",
    [(TOO_MANY, RATE_LIMIT_MAX_ATTEMPTS), (SETTLEMENT, SETTLEMENT_MAX_ATTEMPTS)],
)
def test_a_lasting_failure_stops_after_its_budget(mocker, auth, sleep, failure, budget):
    post = answer(mocker, auth, failure)
    assert auth._request(URI, {}) == {}
    assert sleep.call_count == budget
    assert post.call_count == budget + 1


def test_a_lasting_unavailability_raises_after_its_budget(mocker, auth, sleep):
    auth.unavailable_max_attempts = 3
    auth.unavailable_wait_seconds = 0.5
    post = answer(mocker, auth, UNAVAILABLE)
    with pytest.raises(ServiceUnavailable, match="3 attempts"):
        auth._request(URI, {})
    assert [call.args[0] for call in sleep.call_args_list] == [0.5] * 3
    assert post.call_count == 4


def test_each_kind_of_failure_has_its_own_budget(mocker, auth, sleep):
    auth.unavailable_max_attempts = 1
    post = answer(mocker, auth, [UNAVAILABLE, TOO_MANY, SETTLEMENT, OK])
    assert auth._request(URI, {}) == {"ok": True}
    assert post.call_count == 4
    assert sleep.call_count == 3


@pytest.mark.parametrize("failure", [KeyError("access_token"), RequestError("no")])
def test_a_failed_token_renewal_is_tried_again(mocker, auth, failure):
    renew = mocker.patch.object(auth, "get_new_token", side_effect=[failure, "token"])
    post = answer(mocker, auth, [INVALID_TOKEN, OK])
    assert auth._request(URI, {}) == {"ok": True}
    assert renew.call_count == 2
    assert post.call_count == 2


def test_no_request_is_sent_without_a_new_token(mocker, auth):
    renew = mocker.patch.object(
        auth, "get_new_token", side_effect=KeyError("access_token")
    )
    post = answer(mocker, auth, INVALID_TOKEN)
    assert auth._request(URI, {}) == {}
    assert renew.call_count == TOKEN_MAX_ATTEMPTS
    assert post.call_count == 1


def test_a_token_refused_again_and_again_stops(mocker, auth):
    renew = mocker.patch.object(auth, "get_new_token", return_value="token")
    post = answer(mocker, auth, INVALID_TOKEN)
    assert auth._request(URI, {}) == {}
    assert renew.call_count == TOKEN_MAX_ATTEMPTS
    assert post.call_count == TOKEN_MAX_ATTEMPTS + 1


def test_a_refused_auth_request_does_not_call_itself(mocker, auth):
    post = answer(mocker, auth, INVALID_TOKEN)
    with pytest.raises(KeyError):
        auth.get_new_token()
    assert post.call_count == 1


def test_another_unauthorised_reason_does_not_renew_the_token(mocker, auth):
    renew = mocker.patch.object(auth, "get_new_token")
    answer(
        mocker, auth, {"error": {"code": 13009, "data": {"reason": "scope_exceeded"}}}
    )
    assert auth._request(URI, {}) == {}
    renew.assert_not_called()


def test_a_missing_result_and_error_raises(mocker, auth):
    answer(mocker, auth, {"jsonrpc": "2.0"})
    with pytest.raises(RequestError):
        auth._request(URI, {})


def test_a_scalar_result_is_wrapped(mocker, auth):
    answer(mocker, auth, {"result": 1.5})
    assert auth._request(URI, {}) == {"result": 1.5}
