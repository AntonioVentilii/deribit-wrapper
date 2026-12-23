"""Market data access: instruments, tickers, order books, and price history."""

from __future__ import absolute_import, annotations

import logging
from datetime import datetime

from typing import Any, Literal, Optional, overload

import pandas as pd
from progressbar import progressbar

from .authentication import Authentication
from .exceptions import PriceUnavailableError
from .utilities import (
    DEFAULT_END,
    DEFAULT_START,
    DatetimeType,
    OrdersType,
    StrikeType,
    from_dt_to_ts,
    from_ts_to_dt,
)

logger = logging.getLogger(__name__)


def name_instrument(
    currency: str,
    expiry: DatetimeType,
    strike: Optional[StrikeType] = None,
    opt_type: Optional[str] = None,
) -> str:
    """Build a Deribit instrument name from currency, expiry, and optional strike/type."""
    name = f"{currency}-{pd.to_datetime(expiry).strftime('%e%b%y').strip()}"
    if strike is not None and opt_type is not None:
        k = float(strike)
        name += (
            f"-{int(k) if k.is_integer() else k}-{'c' if opt_type == 'call' else 'p'}"
        )
    return name.upper()


def name_option(
    currency: str, expiry: DatetimeType, strike: StrikeType, opt_type: str
) -> str:
    """Build a Deribit option name, e.g. 'BTC-29MAR24-50000-C'."""
    return name_instrument(currency, expiry, strike, opt_type)


def name_future(currency: str, expiry: DatetimeType) -> str:
    """Build a Deribit future name, e.g. 'BTC-29MAR24'."""
    return name_instrument(currency, expiry)


class MarketData(Authentication):
    """Expose Deribit market data: instruments, tickers, books, and history."""

    __GET_CONTRACT_SIZE_URI = "/public/get_contract_size"
    __GET_CURRENCY_URI = "/public/get_currencies"
    __GET_TICKER_URI = "/public/ticker"
    __GET_BOOK_BY_CURRENCY_URI = "/public/get_book_summary_by_currency"
    __GET_BOOK_BY_INSTRUMENT_URI = "/public/get_book_summary_by_instrument"
    __GET_INSTRUMENTS_URI = "/public/get_instruments"
    __GET_INSTRUMENT_URI = "/public/get_instrument"
    __GET_MARKET_DATA_HISTORY = "/public/get_tradingview_chart_data"

    def __init__(
        self,
        env: str = "prod",
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        private_key: str | bytes | Any | None = None,
        auth_method: str = "credentials",
        private_key_password: str | bytes | None = None,
        progress_bar_desc: Optional[str] = None,
    ):
        """Create a market data client, optionally labelling its progress bars."""
        super().__init__(
            env=env,
            client_id=client_id,
            client_secret=client_secret,
            private_key=private_key,
            auth_method=auth_method,
            private_key_password=private_key_password,
        )
        self.progress_bar_desc = progress_bar_desc

    def get_contract_size(self, asset: str):
        """Return the contract size for an instrument, or {} if unavailable."""
        r = self._request(self.__GET_CONTRACT_SIZE_URI, {"instrument_name": asset})
        if "contract_size" not in r:
            logger.warning("No result found for asset %s.", asset)
            return {}
        return r["contract_size"]

    def get_currencies(self) -> list[dict]:
        """Return the raw list of currencies supported by the exchange."""
        return self._request(self.__GET_CURRENCY_URI, {})

    @property
    def currencies(self) -> list[str]:
        """Return the sorted list of supported currency codes."""
        return sorted(pd.DataFrame(self.get_currencies())["currency"])

    def get_complete_market_book(self) -> pd.DataFrame:
        """Return the book summary for every supported currency."""
        return self.get_market_book(currency=self.currencies)

    def get_market_book(
        self,
        currency: Optional[str | list[str]] = None,
        instrument: Optional[str | list[str]] = None,
    ) -> pd.DataFrame:
        """Return the book summary for the given currencies or instruments."""
        if currency is not None and instrument is not None:
            raise ValueError("Provide either 'currency' or 'instrument', not both.")
        if currency is not None:
            uri = self.__GET_BOOK_BY_CURRENCY_URI
            key = "currency"
            values = [currency] if isinstance(currency, str) else currency
        elif instrument is not None:
            uri = self.__GET_BOOK_BY_INSTRUMENT_URI
            key = "instrument_name"
            values = [instrument] if isinstance(instrument, str) else instrument
        else:
            raise ValueError("Either 'currency' or 'instrument' must be provided.")
        frames = []
        for value in values:
            df_temp = pd.DataFrame(self._request(uri, {key: value}))
            df_temp.dropna(axis=1, how="all", inplace=True)
            frames.append(df_temp)
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    @overload
    def get_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        kind: Optional[str] = ...,
        as_list: Literal[False] = ...,
    ) -> pd.DataFrame: ...

    @overload
    def get_instruments(
        self,
        currencies: Optional[str | list[str]],
        kind: Optional[str],
        as_list: Literal[True],
    ) -> list[str]: ...

    @overload
    def get_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        kind: Optional[str] = ...,
        *,
        as_list: Literal[True],
    ) -> list[str]: ...

    @overload
    def get_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        kind: Optional[str] = ...,
        as_list: bool = ...,
    ) -> pd.DataFrame | list[str]: ...

    def get_instruments(
        self,
        currencies: Optional[str | list[str]] = None,
        kind: Optional[str] = None,
        as_list: bool = False,
    ) -> pd.DataFrame | list[str]:
        """Return active and expired instruments, deduplicated and sorted."""
        uri = self.__GET_INSTRUMENTS_URI
        params = {"currency": "", "expired": False}
        if kind is not None:
            params["kind"] = kind
        if currencies is None:
            currencies = self.currencies
        else:
            currencies = [currencies] if isinstance(currencies, str) else currencies
        frames = []
        for currency in currencies:
            params["currency"] = currency
            params["expired"] = False
            frames.append(pd.DataFrame(self._request(uri, params)))
            params["expired"] = True
            frames.append(pd.DataFrame(self._request(uri, params)))
        ret = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        if not ret.empty:
            ret.drop_duplicates(subset=["instrument_name"], inplace=True)
            ret.sort_values(
                by=["kind", "base_currency", "expiration_timestamp"], inplace=True
            )
        if as_list:
            return ret["instrument_name"].to_list() if not ret.empty else []
        return ret

    def get_instrument(self, instrument: str) -> dict:
        """Return the full instrument definition for the given name."""
        return self._request(self.__GET_INSTRUMENT_URI, {"instrument_name": instrument})

    def get_base_currency(self, instrument: str) -> str:
        """Return the base currency of an instrument."""
        return self.get_instrument(instrument)["base_currency"]

    def get_min_trade_amount(self, instrument: str) -> float:
        """Return the minimum trade amount of an instrument."""
        return self.get_instrument(instrument)["min_trade_amount"]

    def get_kind(self, instrument: str) -> str:
        """Return the kind of an instrument, e.g. 'future' or 'option'."""
        return self.get_instrument(instrument)["kind"]

    def get_expiry_timestamp(self, instrument: str) -> int:
        """Return an instrument's expiry as an epoch timestamp in milliseconds."""
        return self.get_instrument(instrument)["expiration_timestamp"]

    def get_expiry_date(self, instrument: str) -> datetime:
        """Return an instrument's expiry as a datetime."""
        return from_ts_to_dt(self.get_expiry_timestamp(instrument))

    @overload
    def get_future_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        as_list: Literal[False] = ...,
    ) -> pd.DataFrame: ...

    @overload
    def get_future_instruments(
        self,
        currencies: Optional[str | list[str]],
        as_list: Literal[True],
    ) -> list[str]: ...

    @overload
    def get_future_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        *,
        as_list: Literal[True],
    ) -> list[str]: ...

    @overload
    def get_future_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        as_list: bool = ...,
    ) -> pd.DataFrame | list[str]: ...

    def get_future_instruments(
        self, currencies: Optional[str | list[str]] = None, as_list: bool = False
    ) -> pd.DataFrame | list[str]:
        """Return future instruments for the given currencies."""
        if as_list:
            return self.get_instruments(
                currencies=currencies, kind="future", as_list=True
            )
        return self.get_instruments(currencies=currencies, kind="future")

    @overload
    def get_option_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        as_list: Literal[False] = ...,
    ) -> pd.DataFrame: ...

    @overload
    def get_option_instruments(
        self,
        currencies: Optional[str | list[str]],
        as_list: Literal[True],
    ) -> list[str]: ...

    @overload
    def get_option_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        *,
        as_list: Literal[True],
    ) -> list[str]: ...

    @overload
    def get_option_instruments(
        self,
        currencies: Optional[str | list[str]] = ...,
        as_list: bool = ...,
    ) -> pd.DataFrame | list[str]: ...

    def get_option_instruments(
        self, currencies: Optional[str | list[str]] = None, as_list: bool = False
    ) -> pd.DataFrame | list[str]:
        """Return option instruments for the given currencies."""
        if as_list:
            return self.get_instruments(
                currencies=currencies, kind="option", as_list=True
            )
        return self.get_instruments(currencies=currencies, kind="option")

    def get_nth_future(
        self, currency: str, n: int, ref_date: Optional[datetime] = None
    ) -> str | None:
        """Return the nth future by expiry after a margin past the reference date."""
        futures = self.get_future_instruments(currencies=currency)
        if futures.empty:
            return None
        margin = (ref_date or pd.Timestamp.now()) + pd.DateOffset(days=1, hours=1)
        df = futures[futures["quote_currency"] != "USDC"]
        df = df[df["is_active"]]
        df = df[df["expiration_timestamp"] >= from_dt_to_ts(margin)]
        if df.empty:
            return None
        return df.nsmallest(n, columns="expiration_timestamp")["instrument_name"].iloc[
            -1
        ]

    def get_first_future(
        self, currency: str, ref_date: Optional[datetime] = None
    ) -> str | None:
        """Return the nearest future for a currency."""
        return self.get_nth_future(currency, n=1, ref_date=ref_date)

    def get_closest_strike_by_future(self, future: str) -> float:
        """Return the option strike closest to the future's last price."""
        last_price = self.last_price(future)
        instrument = self.get_instrument(future)
        df = self.get_option_instruments(currencies=instrument["base_currency"])
        strikes = df.loc[
            df["expiration_timestamp"] == instrument["expiration_timestamp"], "strike"
        ]
        return strikes.loc[(strikes - last_price).abs().idxmin()]

    def get_closest_strike(self, currency: str, expiry: DatetimeType) -> float:
        """Return the closest option strike for a currency and expiry."""
        return self.get_closest_strike_by_future(name_future(currency, expiry))

    def min_trade_amount(
        self, instruments: Optional[str | list[str]] = None
    ) -> pd.Series:
        """Return minimum trade amounts as a Series indexed by instrument name."""
        df = self.get_instruments()
        df.set_index("instrument_name", inplace=True)
        if instruments is not None:
            wanted = (
                [instruments] if isinstance(instruments, str) else list(instruments)
            )
            df = df.loc[wanted, :]
        return df["min_trade_amount"]

    def check_min_trade_amount(self, orders: OrdersType) -> bool:
        """Return True if every order size meets its instrument's minimum."""
        minimums = self.min_trade_amount([order[0] for order in orders])
        return bool((minimums <= [abs(order[1]) for order in orders]).all())

    def get_ticker(self, asset: str) -> dict:
        """Return the ticker for an instrument."""
        return self._request(self.__GET_TICKER_URI, {"instrument_name": asset})

    def last_price(self, asset: str) -> float:
        """Return the last traded price, falling back to the mark price."""
        ticker = self.get_ticker(asset)
        price = ticker.get("last_price")
        if price is not None:
            return price
        logger.warning("Using mark price instead of last price for asset %s.", asset)
        mark_price = ticker.get("mark_price")
        if mark_price is None:
            raise PriceUnavailableError(f"No price available for asset {asset}.")
        return mark_price

    def mid_price(self, asset: str) -> float:
        """Return the bid/ask mid price, falling back to one side or the mark price."""
        ticker = self.get_ticker(asset)
        bid = ticker["best_bid_price"]
        ask = ticker["best_ask_price"]
        if bid is None and ask is None:
            bid = ask = ticker["mark_price"]
            logger.warning("Using mark price instead of mid price for asset %s.", asset)
        elif bid is None:
            bid = ask
            logger.warning("No bid available for mid calculation for asset %s.", asset)
        elif ask is None:
            ask = bid
            logger.warning("No ask available for mid calculation for asset %s.", asset)
        return (bid + ask) / 2

    def get_market_data_history(
        self,
        asset: str,
        start_date: Optional[str | datetime] = None,
        end_date: Optional[str | datetime] = None,
        resolution: str = "1D",
    ) -> pd.DataFrame:
        """Return OHLC chart history for an instrument as a DataFrame."""
        ret = self._request(
            self.__GET_MARKET_DATA_HISTORY,
            {
                "instrument_name": asset,
                "start_timestamp": from_dt_to_ts(
                    pd.to_datetime(start_date or DEFAULT_START)
                ),
                "end_timestamp": from_dt_to_ts(pd.to_datetime(end_date or DEFAULT_END)),
                "resolution": resolution,
            },
        )
        status = ret.pop("status", None)
        df = pd.DataFrame(ret)
        if status == "ok":
            df["datetime"] = df["ticks"].apply(from_ts_to_dt)
            df["date"] = df["datetime"].dt.date
            df.set_index("date", inplace=True)
        else:
            logger.warning("%s: no data found for asset %s", status, asset)
        return df

    def get_market_data(
        self,
        assets: Optional[list[str]] = None,
        start_date: Optional[str | datetime] = None,
        end_date: Optional[str | datetime] = None,
    ) -> pd.DataFrame:
        """Return concatenated price history for multiple instruments."""
        if assets is None:
            assets = self.get_instruments(as_list=True)
        frames = []
        prefix = (
            f"{self.progress_bar_desc}: Market data"
            if self.progress_bar_desc
            else "Market data"
        )
        for asset in progressbar(assets, prefix=prefix, redirect_stdout=True):
            ret = self.get_market_data_history(asset, start_date, end_date)
            ret["instrument_name"] = asset
            ret.set_index("instrument_name", append=True, inplace=True)
            frames.append(ret)
        df = pd.concat(frames) if frames else pd.DataFrame()
        df.sort_index(inplace=True)
        return df
