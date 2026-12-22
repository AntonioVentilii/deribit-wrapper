# Handle an API error code or a retry

Error handling and retries are a frequent fix in the history (the retry loops of `_handle_error`, the timeout, the
unavailable-venue budget). They decide what a caller sees when the venue says no, so on a trading or account call
the behaviour is Antonio's decision: ask before changing it ([`governance.md`](../governance.md)).

1. **Find the code** in the [Deribit error list](https://docs.deribit.com/) and in
   `Authentication._handle_error` ([`authentication.py:189`](../../../deribit_wrapper/authentication.py#L189)).
2. **Decide where it belongs.** A code that means the same for every call (a rate limit, an expired token, the venue
   unavailable) is handled in `_handle_error`, in a `_handle_<reason>` method of its own. A code that only one
   endpoint returns is not handled after `_request` with `r.get("code")`: that branch never runs today (anti-pattern
   6 in [`patterns.md`](../patterns.md#anti-patterns)). Ask Antonio how it should reach the caller.
3. **Retries are bounded.** A new retry loop has a budget, a constant with a per-client override when a caller may
   want another one, and a typed exception when the budget runs out (`UNAVAILABLE_MAX_ATTEMPTS` and
   `ServiceUnavailable`, [`authentication.py:280-297`](../../../deribit_wrapper/authentication.py#L280-L297)).
4. **Log the path, never the params**: they carry credentials on the auth call
   ([`authentication.py:184-188`](../../../deribit_wrapper/authentication.py#L184-L188)).
5. **A new failure the caller must handle** is an exception in [`exceptions.py`](../../../deribit_wrapper/exceptions.py)
   under `RequestError`, listed in [`reusability.md`](../reusability.md#exceptions-and-warnings-exceptionspy).
6. **Test it** with `_request` patched to answer the error and `time.sleep` patched: the retry count, the result
   after a success, and the exception when the budget runs out
   ([`tests/test_authentication.py`](../../../tests/test_authentication.py)).
7. `make all`, then a pull request titled `fix: ...`.
