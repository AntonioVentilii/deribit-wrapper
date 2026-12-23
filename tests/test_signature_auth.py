import hashlib
import hmac
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from deribit_wrapper import DeribitClient
from deribit_wrapper.authentication import Authentication
from deribit_wrapper.exceptions import DeribitClientWarning

token_mock_response = {
    "access_token": "sig_access_token",
    "expires_in": 3600,
    "refresh_token": "sig_refresh_token",
}


def test_signature_symmetric_init():
    """Test initializing with symmetric signature auth_method."""
    auth = Authentication(
        env="test",
        client_id="dummy_id",
        client_secret="dummy_secret",
        auth_method="signature",
    )
    assert auth.auth_method == "signature"
    assert auth.client_id == "dummy_id"
    assert auth.client_secret == "dummy_secret"


def test_signature_asymmetric_init_from_pkey_obj():
    """Test initializing with asymmetric private key object."""
    private_key = ed25519.Ed25519PrivateKey.generate()
    auth = Authentication(env="test", client_id="dummy_id", private_key=private_key)
    # private_key promotion should auto-set auth_method to 'asymmetric'
    assert auth.auth_method == "asymmetric"
    assert auth.client_id == "dummy_id"
    assert auth.private_key == private_key


def test_symmetric_signature_calculation():
    """Test that HMAC-SHA256 signature is calculated correctly."""
    client_secret = "my_secret_key"
    auth = Authentication(
        env="test",
        client_id="dummy_id",
        client_secret=client_secret,
        auth_method="signature",
    )

    timestamp = 1715678900000
    nonce = "random_nonce"
    data = ""

    sig = auth._generate_signature(timestamp, nonce, data)

    # Manually calculate expected signature
    message = f"{timestamp}\n{nonce}\n{data}".encode("utf-8")
    expected = hmac.new(
        client_secret.encode("utf-8"), message, hashlib.sha256
    ).hexdigest()

    assert sig == expected


def _write_key(tmp_path, key, password=None):
    enc = (
        serialization.BestAvailableEncryption(password)
        if password
        else serialization.NoEncryption()
    )
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=enc,
    )
    path = tmp_path / "key.pem"
    path.write_bytes(pem)
    return path, pem


@pytest.mark.parametrize("form", ["key object", "PEM content", "file path"])
def test_asymmetric_signature_is_verified_by_the_public_key(tmp_path, form):
    """Test signing with each form the private key can be given in."""
    key = ed25519.Ed25519PrivateKey.generate()
    path, pem = _write_key(tmp_path, key)
    private_key = {
        "key object": key,
        "PEM content": pem.decode("utf-8"),
        "file path": str(path),
    }[form]
    auth = Authentication(env="test", client_id="dummy_id", private_key=private_key)
    signature = auth._generate_signature(1715678900000, "random_nonce", "")
    # raises InvalidSignature when the signature is wrong
    key.public_key().verify(bytes.fromhex(signature), b"1715678900000\nrandom_nonce\n")


@pytest.mark.parametrize(
    "credentials",
    [
        {"client_secret": "my_secret", "auth_method": "signature"},
        {"private_key": ed25519.Ed25519PrivateKey.generate()},
    ],
)
def test_get_new_token_with_a_signature(credentials):
    """Test the client_signature grant with a secret and with a private key."""
    auth = Authentication(env="test", client_id="my_id", **credentials)
    with patch.object(
        auth, "_request", return_value=token_mock_response
    ) as mock_request:
        assert auth.get_new_token() == "sig_access_token"

    mock_request.assert_called_once()
    uri, params = mock_request.call_args.args
    assert uri == "/public/auth"
    assert params["grant_type"] == "client_signature"
    assert params["client_id"] == "my_id"
    assert params["data"] == ""
    assert {"timestamp", "nonce", "signature"} <= params.keys()


def test_missing_credentials_warnings():
    """Test warning behavior on missing symmetric or asymmetric credentials."""
    # Standard warning when Client Secret/ID is missing in credentials auth_method
    with pytest.warns(DeribitClientWarning):
        Authentication(env="test", auth_method="credentials")

    # Standard warning when Client Secret/ID is missing in signature auth_method
    with pytest.warns(DeribitClientWarning):
        Authentication(env="test", auth_method="signature")

    # Warning when Private Key is missing in asymmetric auth_method
    with pytest.warns(DeribitClientWarning):
        Authentication(env="test", auth_method="asymmetric", client_id="dummy_id")


def test_missing_credentials_exceptions():
    """Test that ValueError is raised on missing credentials under new checks."""
    # Symmetric signature generation error when client_secret is missing
    auth_sym = Authentication(env="test", client_id="dummy_id", auth_method="signature")
    with pytest.raises(
        ValueError, match="Cannot generate signature without Client Secret"
    ):
        auth_sym._generate_signature(1715678900000, "nonce", "")

    # Asymmetric signature generation error when private_key is missing
    auth_asym = Authentication(
        env="test", client_id="dummy_id", auth_method="asymmetric"
    )
    with pytest.raises(
        ValueError, match="Cannot generate asymmetric signature without Private Key"
    ):
        auth_asym._generate_signature(1715678900000, "nonce", "")

    # Token generation error when client_id/secret is missing in credentials
    auth_cred = Authentication(env="test", auth_method="credentials")
    with pytest.raises(
        ValueError,
        match="Cannot generate new token without Client ID and Client Secret",
    ):
        auth_cred.get_new_token()

    # Token generation error when client_id/private_key is missing in asymmetric
    auth_asym_token = Authentication(env="test", auth_method="asymmetric")
    with pytest.raises(
        ValueError, match="Cannot generate new token without Client ID and Private Key"
    ):
        auth_asym_token.get_new_token()


def test_encrypted_key_without_password_gives_clear_error(tmp_path):
    _, pem = _write_key(tmp_path, ed25519.Ed25519PrivateKey.generate(), b"hunter2")
    auth = Authentication(env="test", client_id="id", private_key=pem.decode())
    with pytest.raises(ValueError, match="private_key_password"):
        auth._generate_signature(1, "nonce")


def test_encrypted_key_with_password_signs(tmp_path):
    _, pem = _write_key(tmp_path, ed25519.Ed25519PrivateKey.generate(), b"hunter2")
    auth = Authentication(
        env="test",
        client_id="id",
        private_key=pem.decode(),
        private_key_password="hunter2",
    )
    assert auth._generate_signature(1, "nonce")


def test_private_key_path_that_does_not_exist_is_reported(tmp_path):
    auth = Authentication(
        env="test", client_id="id", private_key=str(tmp_path / "missing.pem")
    )
    with pytest.raises(ValueError, match="neither PEM content nor a readable file"):
        auth._generate_signature(1, "nonce")


def test_private_key_loaded_from_file_path(tmp_path):
    path, _ = _write_key(tmp_path, ed25519.Ed25519PrivateKey.generate())
    auth = Authentication(env="test", client_id="id", private_key=str(path))
    assert auth._generate_signature(1, "nonce")


def test_private_key_is_parsed_only_once(tmp_path):
    path, _ = _write_key(tmp_path, ed25519.Ed25519PrivateKey.generate())
    auth = Authentication(env="test", client_id="id", private_key=str(path))
    auth._generate_signature(1, "a")
    loaded = auth._loaded_private_key
    auth._generate_signature(2, "b")
    assert auth._loaded_private_key is loaded


def test_unsupported_key_type_is_rejected():
    class FakeKey:
        pass

    auth = Authentication(env="test", client_id="id", private_key=FakeKey())
    with pytest.raises(ValueError, match="Unsupported private key type"):
        auth._generate_signature(1, "nonce")


def test_directory_path_is_rejected_not_opened(tmp_path):
    """A directory passes exists() but cannot be read as a key."""
    auth = Authentication(env="test", client_id="id", private_key=str(tmp_path))
    with pytest.raises(ValueError, match="readable file"):
        auth._generate_signature(1, "nonce")


def test_private_key_password_reaches_the_client_constructor(tmp_path):
    """The password must be usable from DeribitClient, not just Authentication."""
    _, pem = _write_key(tmp_path, ed25519.Ed25519PrivateKey.generate(), b"pw")
    client = DeribitClient(
        env="test",
        client_id="id",
        private_key=pem.decode(),
        private_key_password="pw",
    )
    assert client._generate_signature(1, "nonce")


def test_changing_the_password_invalidates_the_cached_key(tmp_path):
    """Updating the password through set_credentials must drop the cached key."""
    _, pem = _write_key(tmp_path, ed25519.Ed25519PrivateKey.generate(), b"pw")
    auth = Authentication(env="test", client_id="id", private_key=pem.decode())
    with pytest.raises(ValueError, match="private_key_password"):
        auth._generate_signature(1, "nonce")
    auth.set_credentials("id", private_key_password="pw")
    assert auth._generate_signature(1, "nonce")
