import json
import os
from unittest import TestCase, skipIf
from unittest.mock import patch

import pytest
from dotenv import load_dotenv

from deribit_wrapper.authentication import Authentication
from deribit_wrapper.exceptions import (
    DeribitClientWarning,
)

load_dotenv()

token_mock_response = {
    "access_token": "new_access_token",
    "expires_in": 3600,
    "refresh_token": "new_refresh_token",
}


@pytest.fixture
def auth_instance():
    """Fixture to create an Authentication instance with credentials loaded from environment variables."""
    client_id = os.environ.get("TEST_CLIENT_ID") or "dummy_id"
    client_secret = os.environ.get("TEST_CLIENT_SECRET") or "dummy_secret"
    return Authentication(env="test", client_id=client_id, client_secret=client_secret)


def test_credentials_set_correctly(auth_instance):
    """Test that client ID and client secret are set correctly from environment variables."""
    expected_id = os.environ.get("TEST_CLIENT_ID") or "dummy_id"
    expected_secret = os.environ.get("TEST_CLIENT_SECRET") or "dummy_secret"
    assert auth_instance.client_id == expected_id
    assert auth_instance.client_secret == expected_secret


def test_warning_raised_when_credentials_not_provided():
    """Test that a warning is raised when credentials are not provided."""
    with pytest.warns(DeribitClientWarning):
        Authentication(env="test")


@patch("deribit_wrapper.authentication.Authentication._request")
def test_authentication_process(mock_request, auth_instance):
    """Test the authentication process, assuming successful token retrieval."""
    # Mock the _request method to return a mock access token response
    mock_request.return_value = token_mock_response

    token = auth_instance.get_new_token()
    assert token == "new_access_token"
    mock_request.assert_called_once()


@patch(
    "deribit_wrapper.authentication.Authentication._request",
    side_effect=Exception(
        "Cannot generate new token without Client ID and Client Secret"
    ),
)
def test_authentication_failure_leads_to_exception(mock_request, auth_instance):
    """Test that an exception is raised when the authentication request fails."""
    with pytest.raises(Exception) as excinfo:
        auth_instance.get_new_token()
    assert "Cannot generate new token without Client ID and Client Secret" in str(
        excinfo.value
    )


def test_get_new_token_retrieves_new_token():
    mock_response = token_mock_response

    with (
        patch("deribit_wrapper.authentication.Authentication._request") as mock_request,
        patch(
            "deribit_wrapper.authentication.Authentication.create_new_scope",
            return_value="session:fixed_session_name",
        ) as mock_create_new_scope,
    ):
        mock_request.return_value = mock_response

        auth = Authentication(
            env="test", client_id="dummy_id", client_secret="dummy_secret"
        )
        new_token = auth.get_new_token()

        assert new_token == "new_access_token"
        mock_request.assert_called_once_with(
            "/public/auth",
            {
                "grant_type": "client_credentials",
                "client_id": "dummy_id",
                "client_secret": "dummy_secret",
                "scope": "session:fixed_session_name",
            },
        )
        mock_create_new_scope.assert_called()


@skipIf(
    not os.environ.get("TEST_CLIENT_ID") or not os.environ.get("TEST_CLIENT_SECRET"),
    "Integration tests require TEST_CLIENT_ID and TEST_CLIENT_SECRET env variables",
)
class TestDeribitIntegration(TestCase):
    def setUp(self):
        env = "test"
        client_id = os.environ.get("TEST_CLIENT_ID")
        client_secret = os.environ.get("TEST_CLIENT_SECRET")
        self.auth = Authentication(
            env=env, client_id=client_id, client_secret=client_secret
        )

    def test_get_new_token(self):
        token = self.auth.access_token
        self.assertIsNotNone(token)

    def test_get_time(self):
        time = self.auth.get_time()
        self.assertIsInstance(time, int)

    def test_get_api_version(self):
        version = self.auth.get_api_version()
        self.assertIsInstance(version, str)


def test_session_is_reused(auth_instance):
    """Test that the HTTP session is created once and reused across calls."""
    first = auth_instance._session
    second = auth_instance._session
    assert first is second


def test_session_is_per_instance():
    """Test that separate clients do not share an HTTP session."""
    a = Authentication(env="test", client_id="id_a", client_secret="secret_a")
    b = Authentication(env="test", client_id="id_b", client_secret="secret_b")
    assert a._session is not b._session


def test_close_releases_and_is_idempotent(auth_instance):
    """Test that close() shuts the session and is safe to call twice."""
    session = auth_instance._session
    auth_instance.close()
    assert auth_instance._http_session is None
    auth_instance.close()  # idempotent
    assert auth_instance._session is not session  # a new session is created lazily


def test_unavailable_defaults_are_bounded():
    """Test that the default retry budget cannot block for an hour."""
    auth = Authentication(env="test", client_id="id", client_secret="secret")
    worst_case = auth.unavailable_max_attempts * auth.unavailable_wait_seconds
    assert worst_case <= 600


@pytest.mark.parametrize("bad", [0, -1, 2.5, "3", None])
def test_retry_budget_rejects_bad_attempts(auth_instance, bad):
    """Test that a misconfigured attempt count raises a clear error."""
    auth_instance.unavailable_max_attempts = bad
    with pytest.raises(ValueError, match="unavailable_max_attempts"):
        auth_instance._retry_budget()


@pytest.mark.parametrize("bad", [-1, "60", None])
def test_retry_budget_rejects_bad_wait(auth_instance, bad):
    """Test that a misconfigured wait raises a clear error."""
    auth_instance.unavailable_wait_seconds = bad
    with pytest.raises(ValueError, match="unavailable_wait_seconds"):
        auth_instance._retry_budget()


def test_retry_budget_accepts_float_wait(auth_instance):
    """Test that a sub-second wait is allowed and formats without error."""
    auth_instance.unavailable_wait_seconds = 0.5
    assert auth_instance._retry_budget() == (
        auth_instance.unavailable_max_attempts,
        0.5,
    )


def test_request_sends_a_timeout(auth_instance, mocker):
    """Test that every HTTP call carries a timeout so it cannot hang forever."""
    session = mocker.MagicMock()
    session.post.return_value.json.return_value = {"result": {"ok": True}}
    mocker.patch.object(
        type(auth_instance),
        "_session",
        new_callable=mocker.PropertyMock,
        return_value=session,
    )
    auth_instance._request("/public/test", {})
    assert session.post.call_args.kwargs["timeout"] == auth_instance.request_timeout


def test_request_timeout_is_configurable(auth_instance, mocker):
    """Test that a custom timeout is honoured."""
    session = mocker.MagicMock()
    session.post.return_value.json.return_value = {"result": {"ok": True}}
    mocker.patch.object(
        type(auth_instance),
        "_session",
        new_callable=mocker.PropertyMock,
        return_value=session,
    )
    auth_instance.request_timeout = 5
    auth_instance._request("/public/test", {})
    assert session.post.call_args.kwargs["timeout"] == 5


@pytest.mark.parametrize("bad", [None, 0, -1, "30", True])
def test_request_timeout_rejects_values_that_would_hang(auth_instance, bad):
    """Test that a timeout which would disable the guard is refused."""
    auth_instance.request_timeout = bad
    with pytest.raises(ValueError, match="request_timeout"):
        auth_instance._validated_timeout()


def test_request_timeout_accepts_a_float(auth_instance):
    """Test that a sub-second timeout is allowed."""
    auth_instance.request_timeout = 0.5
    assert auth_instance._validated_timeout() == 0.5


def test_refused_refresh_token_falls_back_to_the_credentials(auth_instance, mocker):
    """Test that a client whose refresh token is refused logs in again by itself."""
    grants = []

    def answer(url, data, headers, timeout):
        grant = json.loads(data)["params"]["grant_type"]
        grants.append(grant)
        if grant == "refresh_token":
            error = {"code": 13009, "data": {"reason": "invalid_token"}}
            return mocker.Mock(json=lambda: {"error": error})
        return mocker.Mock(json=lambda: {"result": token_mock_response})

    auth_instance._http_session = mocker.Mock(post=answer)
    auth_instance._refresh_token = "refused"
    assert auth_instance.get_new_token() == "new_access_token"
    assert grants == ["refresh_token", "client_credentials"]
    assert auth_instance._refresh_token == "new_refresh_token"


def test_refused_credentials_are_tried_once(auth_instance, mocker):
    """Test that a login refused after the refresh token does not start over."""
    session = mocker.Mock()
    session.post.return_value.json.return_value = {"error": {"code": 13004}}
    auth_instance._http_session = session
    auth_instance._refresh_token = "refused"
    with pytest.raises(KeyError):
        auth_instance.get_new_token()
    assert session.post.call_count == 2
