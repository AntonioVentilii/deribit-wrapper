import os

import pytest
from dotenv import load_dotenv

from deribit_wrapper.trading import Trading

load_dotenv()

client_id = os.environ.get("TEST_CLIENT_ID")
client_secret = os.environ.get("TEST_CLIENT_SECRET")


@pytest.fixture
def live_trading():
    client = Trading(
        env="test",
        client_id="dummy_id",
        client_secret="dummy_secret",
        simulated=False,
    )
    return client
