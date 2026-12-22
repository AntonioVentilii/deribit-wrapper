# Wrap a new Deribit endpoint

The most common feature in the history (`close_position`, `get_open_orders`, `cancel_by_label`,
`cancel_all_by_kind_or_type`).

1. **Read the endpoint** in the [Deribit API docs](https://docs.deribit.com/): its path, parameters, result and
   error codes. Check [`reusability.md`](../reusability.md) and the class for a method that already calls it.
2. **Pick the class** by topic ([`structure.md`](../structure.md)): `/public` market endpoints in `MarketData`,
   `/private` account endpoints in `AccountManagement`, `/private` trading endpoints in `Trading`.
3. **Add the path** as a private constant in the class's block at the top
   (`__CANCEL_BY_LABEL = "/private/cancel_by_label"`, [`trading.py:32`](../../../deribit_wrapper/trading.py#L32)).
4. **Write the method**: a name that says what it returns, typed arguments, a one-line docstring, the payload with
   optional parameters only when given, one `self._request(uri, params)` call, and the result returned directly
   ([`patterns.md`](../patterns.md#endpoints)). A list becomes a `DataFrame`; a per-currency endpoint follows the
   fan-out pattern.
5. **State-changing trading call?** Check `self.simulated` first and return a local result marked with
   `SIMULATION_INFO`, in the shape of the live answer, without any private request
   ([`patterns.md`](../patterns.md#simulated-mode)).
6. **Test it** in `tests/test_<module>.py` with `record_requests`: the path and payload sent, what the method
   returns, and for a trading call that the simulated client sends nothing ([`testing.md`](../testing.md)).
7. **Document it**: the user-facing list in [`README.md`](../../../README.md) when it is a main feature, and
   [`reusability.md`](../reusability.md) when other methods will build on it.
8. `make all`, then a pull request titled ``feat: integrate `endpoint_name` endpoint``.
