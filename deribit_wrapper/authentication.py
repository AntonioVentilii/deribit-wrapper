"""Authentication, token lifecycle, and the low-level JSON-RPC request layer."""

from __future__ import absolute_import, annotations

import hashlib
import hmac
import json
import logging
import os
import time
import uuid
import warnings
from typing import Any, Optional

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from requests import Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .base import DeribitBase
from .exceptions import DeribitClientWarning, ServiceUnavailable, RequestError
from .utilities import ParamsType, ScopeType, seconds_to_hms

logger = logging.getLogger(__name__)

# Bounded by default so a stalled venue cannot block a caller for an hour;
# override per client via unavailable_max_attempts / unavailable_wait_seconds.
UNAVAILABLE_MAX_ATTEMPTS = 5
UNAVAILABLE_WAIT_SECONDS = 60

# requests has no default timeout, so without this a stalled connection
# blocks the caller indefinitely; override per client via request_timeout
REQUEST_TIMEOUT_SECONDS = 30


class Authentication(DeribitBase):  # pylint: disable=too-many-instance-attributes
    """Authenticate against the Deribit API and issue JSON-RPC requests."""

    __AUTH = "/public/auth"

    __GET_TIME = "/public/get_time"
    __STATUS = "/public/status"
    __TEST = "/public/test"

    def __init__(
        self,
        env: str = "prod",
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        private_key: str | bytes | Any | None = None,
        auth_method: str = "credentials",
        private_key_password: str | bytes | None = None,
    ):
        """Create an authenticated client using credentials, a signature secret, or a private key."""
        super().__init__(env=env)
        self._client_id: str | None = None
        self._client_secret: str | None = None
        self._private_key: str | bytes | Any | None = None
        self._private_key_password = private_key_password
        self._loaded_private_key: Any = None
        self._auth_method = auth_method
        self._access_token: str | None = None
        self._token_expiry: int | None = None
        self._refresh_token: str | None = None
        self.set_credentials(
            client_id, client_secret, private_key=private_key, auth_method=auth_method
        )
        self._http_session: Session | None = None
        self.unavailable_max_attempts = UNAVAILABLE_MAX_ATTEMPTS
        self.unavailable_wait_seconds = UNAVAILABLE_WAIT_SECONDS
        self.request_timeout = REQUEST_TIMEOUT_SECONDS

    @property
    def client_id(self) -> str | None:
        """Return the configured client ID."""
        return self._client_id

    @property
    def client_secret(self) -> str | None:
        """Return the configured client secret."""
        return self._client_secret

    @property
    def private_key(self) -> str | bytes | Any | None:
        """Return the configured private key for asymmetric authentication."""
        return self._private_key

    @property
    def auth_method(self) -> str | None:
        """Return the authentication method ('credentials', 'signature', or 'asymmetric')."""
        return self._auth_method

    def set_credentials(
        self,
        client_id: str | None,
        client_secret: Optional[str] = None,
        private_key: str | bytes | Any | None = None,
        auth_method: Optional[str] = None,
        private_key_password: str | bytes | None = None,
    ):
        """Set credentials and infer the authentication method from the inputs."""
        if private_key_password is not None:
            self._private_key_password = private_key_password
            self._loaded_private_key = None
        if auth_method is not None:
            self._auth_method = auth_method

        if private_key is not None:
            self._private_key = private_key
            self._loaded_private_key = None
            if self._auth_method == "credentials":
                self._auth_method = "asymmetric"

        self._client_id = client_id
        self._client_secret = client_secret
        self._drop_tokens()

        if self._auth_method == "asymmetric":
            if not client_id or not self._private_key:
                txt = "Client ID or Private Key not provided. Only 'public' requests will be available."
                warnings.warn(txt, DeribitClientWarning)
        else:
            if not client_id or not client_secret:
                txt = "Client ID or Client Secret not provided. Only 'public' requests will be available."
                warnings.warn(txt, DeribitClientWarning)

    def _drop_tokens(self) -> None:
        # A token stays valid for the account and environment that issued it, so
        # keeping it across a change would send orders there
        self._access_token = None
        self._token_expiry = None
        self._refresh_token = None

    def _on_env_change(self) -> None:
        self._drop_tokens()

    @property
    def _session(self) -> Session:
        if self._http_session is None:
            session = Session()
            retry = Retry(connect=3, backoff_factor=0.5)
            adapter = HTTPAdapter(max_retries=retry)
            session.mount("http://", adapter)
            session.mount("https://", adapter)
            self._http_session = session
        return self._http_session

    def close(self):
        """Close the underlying HTTP session and release its connections."""
        if self._http_session is not None:
            self._http_session.close()
            self._http_session = None

    def _request(self, uri: str, params: ParamsType, give_results: bool = True) -> Any:
        data = {"jsonrpc": "2.0", "id": 1, "method": uri, "params": params}
        headers = None
        if uri.startswith("/private"):
            token = self.access_token
            if not token:
                raise RequestError(
                    f"Cannot call the private endpoint {uri} without an access token."
                )
            headers = {"Authorization": "bearer " + token}
        r = self._session.post(
            url=self.api_url,
            data=json.dumps(data),
            headers=headers,
            timeout=self._validated_timeout(),
        )

        if give_results:
            ret = r.json()
            if "result" in ret:
                ret = ret["result"]
            elif "error" in ret:
                ret = ret["error"]
                error_code = ret.get("code")
                error_data = ret.get("data", {})
                return self._handle_error(
                    uri, params, error_code, error_data, give_results=give_results
                )
            else:
                raise RequestError(ret)

            if not isinstance(ret, dict) and not isinstance(ret, list):
                ret = {"result": ret}

        else:
            ret = r

        return ret

    # The logging calls in these handlers report `uri`, which is always one of the
    # hardcoded endpoint constants above ("/private/buy", "/public/auth", ...) and
    # never credential material. CodeQL's clear-text-logging query taints it
    # because the params dict, which does carry client_secret on the auth grant,
    # is threaded through the same handlers for the retry; hence the suppressions.
    def _handle_error(
        self,
        uri: str,
        params: ParamsType,
        error_code: int,
        error_data: dict,
        give_results: bool,
    ) -> dict:
        if error_code == 10028:
            return self._handle_too_many_requests(
                uri, params, error_data, give_results=give_results
            )
        if error_code == 13009:
            return self._handle_unauthorised(
                uri, params, error_data, give_results=give_results
            )
        if error_code == 13028:
            return self._handle_temporarily_unavailable(
                uri, params, give_results=give_results
            )
        if error_code == 10041:
            return self._handle_settlement_in_progress(
                uri, params, give_results=give_results
            )
        if error_code == -32602:
            self._handle_invalid_params(uri, error_data)
        else:
            # codeql[py/clear-text-logging-sensitive-data]
            logger.error("Error code %s for request %s.", error_code, uri)
        return {}

    def _handle_too_many_requests(
        self, uri: str, params: ParamsType, error_data: dict, give_results: bool
    ) -> dict:
        wait = error_data.get("wait", 1)
        # codeql[py/clear-text-logging-sensitive-data]
        logger.warning(
            "Too many requests for URI %s. Waiting %s...", uri, seconds_to_hms(wait)
        )
        time.sleep(wait)
        return self._request(uri, params, give_results=give_results)

    def _handle_unauthorised(
        self, uri: str, params: ParamsType, error_data: dict, give_results: bool
    ) -> dict:
        reason = error_data.get("reason")
        if reason == "invalid_token":
            max_attempts = 3
            for i in range(max_attempts):
                logger.warning(
                    "Invalid token. Trying to get a new one. Attempt %s of %s...",
                    i + 1,
                    max_attempts,
                )
                try:
                    self.get_new_token()
                except (RequestError, KeyError):
                    # get_new_token raises KeyError when the auth endpoint
                    # returns an error payload instead of a token
                    continue
                return self._request(uri, params, give_results=give_results)
        return {}

    def _validated_timeout(self) -> float:
        """Return the request timeout, rejecting values that would disable it."""
        timeout = self.request_timeout
        # requests treats None as "wait forever", which is the hang this guards
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool):
            raise ValueError(
                f"request_timeout must be a positive number, got {timeout!r}."
            )
        if timeout <= 0:
            raise ValueError(
                f"request_timeout must be greater than 0, got {timeout!r}."
            )
        return timeout

    def _retry_budget(self) -> tuple[int, float]:
        """Return the validated retry budget, rejecting misconfigured values."""
        attempts = self.unavailable_max_attempts
        wait = self.unavailable_wait_seconds
        if not isinstance(attempts, int) or attempts < 1:
            raise ValueError(
                f"unavailable_max_attempts must be an integer >= 1, got {attempts!r}."
            )
        if not isinstance(wait, (int, float)) or wait < 0:
            raise ValueError(
                f"unavailable_wait_seconds must be a non-negative number, got {wait!r}."
            )
        return attempts, wait

    def _handle_temporarily_unavailable(
        self, uri: str, params: ParamsType, give_results: bool
    ) -> dict:
        max_attempts, wait = self._retry_budget()
        for i in range(max_attempts):
            logger.warning(
                "Temporarily unavailable. Waiting %s [%s/%s]...",
                seconds_to_hms(int(wait)),
                i + 1,
                max_attempts,
            )
            time.sleep(wait)
            ret = self._request(uri, params, give_results=give_results)
            if ret.get("code") != 13028:
                return ret
        raise ServiceUnavailable(
            f"Service temporarily unavailable after {max_attempts} attempts."
        )

    def _handle_settlement_in_progress(
        self, uri: str, params: ParamsType, give_results: bool
    ) -> dict:
        max_attempts = 60
        for i in range(max_attempts):
            logger.info(
                "Settlement in progress. Waiting 1 second [%s/%s]...",
                i + 1,
                max_attempts,
            )
            time.sleep(1)
            ret = self._request(uri, params, give_results=give_results)
            if isinstance(ret, dict) and ret.get("code") != 10041:
                return ret
            if not isinstance(ret, dict):
                return ret
        return {}

    def _handle_invalid_params(self, uri: str, error_data: dict):
        param = error_data.get("param")
        reason = error_data.get("reason")
        # codeql[py/clear-text-logging-sensitive-data]
        logger.error(
            "Invalid params for request %s: param=%s, reason=%s", uri, param, reason
        )

    @property
    def access_token(self) -> str | None:
        """Return a valid access token, refreshing it first if expired."""
        self.refresh_token_if_expired()
        return self._access_token

    def is_token_expired(self) -> bool:
        """Return True if the access token is missing or expires within a minute."""
        if self._token_expiry is None or self._access_token is None:
            return True
        current_time = int(time.time())
        buffer = 60
        return current_time >= self._token_expiry - buffer

    def refresh_token_if_expired(self):
        """Fetch a new access token if the current one is expired."""
        if self.is_token_expired():
            self.get_new_token()

    def create_new_scope(
        self,
        session_name: Optional[str] = None,
        account: Optional[ScopeType] = None,
        trade: Optional[ScopeType] = None,
        wallet: Optional[ScopeType] = None,
        block_trade: Optional[ScopeType] = None,
        expires_in: int = 0,
        ip: str = "",
    ) -> str:
        """Build a scope string for token requests from the given permissions."""
        scope_parts = []

        if session_name is None:
            unique_part = uuid.uuid4()
            timestamp = int(time.time())
            session_name = f"{self.instance_name}_{timestamp}_{unique_part.hex}"
        scope_parts.append(f"session:{session_name}")

        if account:
            scope_parts.append(f"account:{account}")

        if trade:
            scope_parts.append(f"trade:{trade}")

        if wallet:
            scope_parts.append(f"wallet:{wallet}")

        if block_trade:
            scope_parts.append(f"block_trade:{block_trade}")

        if expires_in > 0:
            scope_parts.append(f"expires:{expires_in}")

        if ip:
            scope_parts.append(f"ip:{ip}")

        final_scope = " ".join(scope_parts)
        return final_scope

    def _load_private_key(self):
        """Load and cache the private key from a path, PEM content, or key object."""
        if self._loaded_private_key is not None:
            return self._loaded_private_key

        pkey = self._private_key
        if isinstance(pkey, (str, bytes)):
            pkey_bytes = pkey.encode("utf-8") if isinstance(pkey, str) else pkey
            # a str without a PEM header is a path, not key material
            if isinstance(pkey, str) and "-----BEGIN" not in pkey:
                if not os.path.isfile(pkey):
                    raise ValueError(
                        f"private_key is neither PEM content nor a readable file: {pkey!r}"
                    )
                with open(pkey, "rb") as f:
                    pkey_bytes = f.read()
            password = self._private_key_password
            if isinstance(password, str):
                password = password.encode("utf-8")
            try:
                pkey = load_pem_private_key(pkey_bytes, password=password)
            except TypeError as exc:
                raise ValueError(
                    "This private key is encrypted; pass private_key_password."
                ) from exc

        self._loaded_private_key = pkey
        return pkey

    def _generate_signature(self, timestamp: int, nonce: str, data: str = "") -> str:
        r"""Generate the cryptographic signature for client_signature authentication.

        Message to sign format: timestamp + "\n" + nonce + "\n" + data
        """
        message_bytes = f"{timestamp}\n{nonce}\n{data}".encode("utf-8")

        if self._auth_method == "signature":
            if not self.client_secret:
                raise ValueError("Cannot generate signature without Client Secret")
            return hmac.new(
                self.client_secret.encode("utf-8"), message_bytes, hashlib.sha256
            ).hexdigest()

        if self._auth_method != "asymmetric":
            raise ValueError(
                "Signature generation not supported for auth_method "
                f"'{self._auth_method}'"
            )

        if not self._private_key:
            raise ValueError("Cannot generate asymmetric signature without Private Key")

        pkey = self._load_private_key()
        if isinstance(pkey, ed25519.Ed25519PrivateKey):
            return pkey.sign(message_bytes).hex()
        if isinstance(pkey, rsa.RSAPrivateKey):
            return pkey.sign(message_bytes, padding.PKCS1v15(), hashes.SHA256()).hex()
        if isinstance(pkey, ec.EllipticCurvePrivateKey):
            return pkey.sign(message_bytes, ec.ECDSA(hashes.SHA256())).hex()
        raise ValueError(
            f"Unsupported private key type for signing: {type(pkey).__name__}."
        )

    def get_new_token(
        self, use_refresh_token_if_available: bool = True, expires_in: int = 0
    ) -> str:
        """Request a new access token, using the refresh token when available."""
        if self._auth_method == "asymmetric":
            if not self.client_id or not self._private_key:
                raise ValueError(
                    "Cannot generate new token without Client ID and Private Key"
                )
        else:
            if not self.client_id or not self.client_secret:
                raise ValueError(
                    "Cannot generate new token without Client ID and Client Secret"
                )
        uri = self.__AUTH
        scope = self.create_new_scope(expires_in=expires_in)
        params: ParamsType
        if use_refresh_token_if_available and self._refresh_token:
            params = {
                "grant_type": "refresh_token",
                "refresh_token": self._refresh_token,
                "scope": scope,
            }
        else:
            if self._auth_method in ("signature", "asymmetric"):
                timestamp = int(time.time() * 1000)
                nonce = uuid.uuid4().hex
                data = ""
                signature = self._generate_signature(timestamp, nonce, data)
                params = {
                    "grant_type": "client_signature",
                    "client_id": self.client_id,
                    "timestamp": timestamp,
                    "nonce": nonce,
                    "signature": signature,
                    "data": data,
                    "scope": scope,
                }
            else:
                params = {
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "scope": scope,
                }
        r = self._request(uri, params)
        self._access_token = r["access_token"]
        self._token_expiry = int(time.time()) + r["expires_in"]
        self._refresh_token = r["refresh_token"]
        return self._access_token

    def get_time(self) -> int:
        """Return the current Deribit server time in epoch milliseconds."""
        uri = self.__GET_TIME
        r = self._request(uri, {})
        return r["result"]

    def get_status(self) -> dict:
        """Return the Deribit platform status, including any locked currencies."""
        uri = self.__STATUS
        r = self._request(uri, {})
        return r

    def get_locked_currencies(self) -> list[str]:
        """Return the list of currently locked currencies."""
        return self.get_status().get("locked_currencies", [])

    def get_locked_indices(self) -> list[str]:
        """Return the list of currently locked indices."""
        return self.get_status().get("locked_indices", [])

    def test(self) -> dict:
        """Call the API test endpoint and return its response."""
        uri = self.__TEST
        r = self._request(uri, {})
        return r

    def get_api_version(self) -> str:
        """Return the Deribit API version string."""
        return self.test()["version"]
