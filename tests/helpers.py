"""Shared stand-ins for the request layer."""


def record_requests(mocker, client, response=None):
    """Replace `_request`: record every call and answer `response`, or what it returns when callable."""
    calls = []

    def fake_request(uri, params):
        calls.append((uri, dict(params)))
        if callable(response):
            return response(uri, dict(params))
        return {} if response is None else response

    mocker.patch.object(client, "_request", side_effect=fake_request)
    return calls


def record_requests_by_uri(mocker, client, responses):
    """Replace `_request` with a different answer, or function of the params, for each endpoint."""

    def respond(uri, params):
        value = responses[uri]
        return value(params) if callable(value) else value

    return record_requests(mocker, client, respond)
