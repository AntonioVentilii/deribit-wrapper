"""Public entry point exposing the fully assembled Deribit client."""

from __future__ import absolute_import, annotations

import json
import logging
from typing import Optional, Any

from .trading import Trading

logging.getLogger("urllib3").setLevel(logging.ERROR)


class DeribitClient(Trading):
    """Deribit API client combining market data, account management, and trading."""

    def __init__(  # noqa: PLR0913
        self,
        env: str = "prod",
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        private_key: str | bytes | Any | None = None,
        auth_method: str = "credentials",
        private_key_password: str | bytes | None = None,
        progress_bar_desc: Optional[str] = None,
        simulated: bool = True,  # noqa: FBT001, FBT002
    ):
        """Create a client; simulated=True keeps orders local instead of sending them."""
        super().__init__(
            client_id=client_id,
            client_secret=client_secret,
            env=env,
            private_key=private_key,
            auth_method=auth_method,
            private_key_password=private_key_password,
            progress_bar_desc=progress_bar_desc,
            simulated=simulated,
        )


if __name__ == "__main__":
    client = DeribitClient()
    ret_client = client.get_currencies()
    print(json.dumps(ret_client, indent=2))
