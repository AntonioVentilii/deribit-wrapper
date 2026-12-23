"""Market data access: instruments, tickers, order books, and price history."""

from __future__ import absolute_import, annotations

import logging
from collections.abc import Iterator, Sequence
from datetime import datetime

from typing import Any, Literal, Optional, TypeVar, overload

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

T = TypeVar("T")


def name_instrument(
    currency: str,
    expiry: DatetimeType,
    strike: Optional[StrikeType] = None,
    opt_type: Optional[str] = None,
) -> str:
    """Build a Deribit instrument name from currency, expiry, and optional strike/type."""
    c = currency
    t = pd.to_datetime(expiry).strftime("%e%b%y").strip()
    if strike is None or opt_type is None:
        name = "{c}-{t}"
        name = name.format(c=c, t=t)
    else:
        k = float(strike)
        k = int(k) if k.is_integer() else k
        ot = "c" if opt_type == "call" else "p"
        name = "{c}-{t}-{k}-{ot}"
        name = name.format(c=c, t=t, k=k, ot=ot)
    name = name.upper()
    return name


def name_option(
    currency: str, expiry: DatetimeType, strike: StrikeType, opt_type: str
) -> str:
    """Build a Deribit option name, e.g. 'BTC-29MAR24-50000-C'."""
    name = name_instrument(currency, expiry, strike, opt_type)
    return name


def name_future(currency: str, expiry: DatetimeType) -> str:
    """Build a Deribit future name, e.g. 'BTC-29MAR24'."""
    name = name_instrument(currency, expiry)
    return name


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

    def _progress(self, items: Sequence[T], what: str) -> Iterator[T]:
        """Iterate behind a progress bar labelled with this client's description."""
        prefix = f"{self.progress_bar_desc}: {what}" if self.progress_bar_desc else what
        return iter(progressbar(items, prefix=prefix, redirect_stdout=True))

    def get_contract_size(self, asset: str):
        """Return the contract size for an instrument, or {} if unavailable."""
        uri = self.__GET_CONTRACT_SIZE_URI
        params = {"instrument_name": asset}
        r = self._request(uri, params)
        try:
            ret = r["contract_size"]
        except KeyError:
            logger.warning("No result found for asset %s.", asset)
            return {}
        return ret

    def get_currencies(self) -> list[dict]:
        """Return the raw list of currencies supported by the exchange."""
        ret = self._request(self.__GET_CURRENCY_URI, {})
        return ret

    @property
    def currencies(self) -> list[str]:
        """Return the sorted list of supported currency codes."""
        df = pd.DataFrame(self.get_currencies())
        currency_list = list(df["currency"])
        sorted_currency_list = sorted(currency_list)
        return sorted_currency_list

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
            r = self._request(uri, {key: value})
            df_temp = pd.DataFrame(r)
            df_temp.dropna(axis=1, how="all", inplace=True)
            frames.append(df_temp)
        ret = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        return ret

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
        uri = self.__GET_INSTRUMENT_URI
        params = {"instrument_name": instrument}
        r = self._request(uri, params)
        ret = r
        return ret

    def get_base_currency(self, instrument: str) -> str:
        """Return the base currency of an instrument."""
        r = self.get_instrument(instrument)
        ret = r["base_currency"]
        return ret

    def get_min_trade_amount(self, instrument: str) -> float:
        """Return the minimum trade amount of an instrument."""
        r = self.get_instrument(instrument)
        ret = r["min_trade_amount"]
        return ret

    def get_kind(self, instrument: str) -> str:
        """Return the kind of an instrument, e.g. 'future' or 'option'."""
        r = self.get_instrument(instrument)
        ret = r["kind"]
        return ret

    def get_expiry_timestamp(self, instrument: str) -> int:
        """Return an instrument's expiry as an epoch timestamp in milliseconds."""
        r = self.get_instrument(instrument)
        ret = r["expiration_timestamp"]
        return ret

    def get_expiry_date(self, instrument: str) -> datetime:
        """Return an instrument's expiry as a datetime."""
        ts = self.get_expiry_timestamp(instrument)
        ret = from_ts_to_dt(ts)
        return ret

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
        ref_date = ref_date or pd.Timestamp.now()
        margin = ref_date + pd.DateOffset(days=1, hours=1)
        futures = self.get_future_instruments(currencies=currency)
        ret = None
        if not futures.empty:
            df = futures[futures["quote_currency"] != "USDC"]
            df = df[df["is_active"]]
            df.dropna(subset=["expiration_timestamp"])
            df = df[df["expiration_timestamp"] >= from_dt_to_ts(margin)]
            if not df.empty:
                ret = df.nsmallest(n, columns="expiration_timestamp")[
                    "instrument_name"
                ].iloc[-1]
        return ret

    def get_first_future(
        self, currency: str, ref_date: Optional[datetime] = None
    ) -> str | None:
        """Return the nearest future for a currency."""
        return self.get_nth_future(currency, n=1, ref_date=ref_date)

    def get_closest_strike_by_future(self, future: str) -> float:
        """Return the option strike closest to the future's last price."""
        last_price = self.last_price(future)
        instrument = self.get_instrument(future)
        currency = instrument["base_currency"]
        expiry_ts = instrument["expiration_timestamp"]
        df = self.get_option_instruments(currencies=currency)
        df = df[df["expiration_timestamp"] == expiry_ts]
        df["diff"] = abs(df["strike"] - last_price)
        df = df.nsmallest(1, columns="diff")
        ret = df["strike"].iloc[0]
        return ret

    def get_closest_strike(self, currency: str, expiry: DatetimeType) -> float:
        """Return the closest option strike for a currency and expiry."""
        future = name_future(currency, expiry)
        ret = self.get_closest_strike_by_future(future)
        return ret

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
        instruments = [t[0] for t in orders]
        size = [abs(t[1]) for t in orders]
        ret = size >= self.min_trade_amount(instruments)
        return bool(ret.all())

    def get_ticker(self, asset: str) -> dict:
        """Return the ticker for an instrument."""
        uri = self.__GET_TICKER_URI
        params = {"instrument_name": asset}
        ret = self._request(uri, params)
        return ret

    def last_price(self, asset: str) -> float:
        """Return the last traded price, falling back to the mark price."""
        ticker = self.get_ticker(asset)
        ret = ticker.get("last_price")
        if ret is None:
            ret = ticker.get("mark_price")
            logger.warning(
                "Using mark price instead of last price for asset %s.", asset
            )
        if ret is None:
            raise PriceUnavailableError(f"No price available for asset {asset}.")
        return ret

    def mid_price(self, asset: str) -> float:
        """Return the bid/ask mid price, falling back to one side or the mark price."""
        ticker = self.get_ticker(asset)
        bid = ticker["best_bid_price"]
        ask = ticker["best_ask_price"]
        if bid is None and ask is None:
            mark = ticker["mark_price"]
            bid = mark
            ask = mark
            logger.warning("Using mark price instead of mid price for asset %s.", asset)
        elif bid is None:
            bid = ask
            logger.warning("No bid available for mid calculation for asset %s.", asset)
        elif ask is None:
            ask = bid
            logger.warning("No ask available for mid calculation for asset %s.", asset)
        ret = (bid + ask) / 2
        return ret

    def get_market_data_history(
        self,
        asset: str,
        start_date: Optional[str | datetime] = None,
        end_date: Optional[str | datetime] = None,
        resolution: str = "1D",
    ) -> pd.DataFrame:
        """Return OHLC chart history for an instrument as a DataFrame."""
        start_date = start_date or DEFAULT_START
        end_date = end_date or DEFAULT_END
        uri = self.__GET_MARKET_DATA_HISTORY
        start_dt = from_dt_to_ts(pd.to_datetime(start_date))
        end_dt = from_dt_to_ts(pd.to_datetime(end_date))
        params = {
            "instrument_name": asset,
            "start_timestamp": start_dt,
            "end_timestamp": end_dt,
            "resolution": resolution,
        }
        ret = self._request(uri, params)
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
        start_date = start_date or DEFAULT_START
        end_date = end_date or DEFAULT_END
        if assets is None:
            assets = self.get_instruments(as_list=True)
        frames = []
        for asset in self._progress(assets, "Market data"):
            ret = self.get_market_data_history(asset, start_date, end_date)
            ret["instrument_name"] = asset
            ret.set_index("instrument_name", append=True, inplace=True)
            frames.append(ret)
        df = pd.concat(frames) if frames else pd.DataFrame()
        df.sort_index(inplace=True)
        return df
