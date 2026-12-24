# Handle an API error code or a retry

Error handling and retries are a frequent fix in the history. They decide what a caller sees when the venue says no,
so on a trading or account call the behaviour is Antonio's decision: ask before changing it
([`governance.md`](../governance.md)). The code is in
[`authentication.py`](../../../deribit_wrapper/authentication.py).

1. **Find the code** in the [Deribit error list](https://docs.deribit.com/articles/errors) and among the constants at
   the top of `authentication.py`. The list gives some codes two meanings: check the message too.
2. **Decide where it belongs.**
   - A request can recover from it (a rate limit, an expired token, the venue unavailable): add the constant, a branch
     in `_can_retry`, and a method that waits and returns whether to send again, as `_wait_out_settlement` does.
   - The caller has to see it: return it from the `_rejected_result` of the class that owns the endpoint, as `Trading`
     does for the orders and the close, or raise a typed exception from it, as `change_subaccount_name` does. Without
     that override, checking `r.get("code")` after `_request` finds nothing.
3. **Retries are bounded.** `_request` counts the failures of the whole call by code and passes the count. A new retry
   has a budget: a constant, with a per-client override when a caller may want another one. A retry never calls
   `_request` itself, or it would start a new budget.
4. **Log the path, never the params**: they carry credentials on the auth call.
5. **A new failure the caller must handle** is an exception in [`exceptions.py`](../../../deribit_wrapper/exceptions.py)
   under `RequestError`, listed in [`reusability.md`](../reusability.md#exceptions-and-warnings-exceptionspy).
6. **Test it** at the HTTP session with `time.sleep` patched, as [`tests/test_retries.py`](../../../tests/test_retries.py)
   does: the number of requests, the result after a success, and what the caller gets when the budget runs out.
7. `make all`, then a pull request titled `fix: ...`.
