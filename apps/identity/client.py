"""The provider's API (slice ID1): start a hosted session and delete it. The only module that opens a connection, and only while `config.provider_on()`; every call refuses otherwise, so with the switch unset no request can leave."""

import json
import urllib.error
import urllib.request

from . import config


class ProviderError(Exception):
    """The provider could not be reached or refused the call; the message holds no personal data."""


def _call(method, path, payload=None):
    if not config.provider_on():
        raise ProviderError("identity provider is off")
    body = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(  # noqa: S310  (https host from data/identity.json)
        config.host() + path,
        data=body,
        method=method,
        headers={"x-api-key": config.secret("API_KEY"), "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=config.timeout()) as reply:  # noqa: S310
            raw = reply.read()
    except (urllib.error.URLError, OSError, ValueError) as problem:
        raise ProviderError(type(problem).__name__) from problem
    try:
        return json.loads(raw) if raw else {}
    except ValueError as problem:
        raise ProviderError("unreadable answer") from problem


def create_session(check_id, callback):
    """Start a hosted check; returns (session id, address to send the member to). `vendor_data` is our row number: no name, no email."""
    answer = _call(
        "POST",
        "/v2/session/",
        {
            "workflow_id": config.secret("WORKFLOW_ID"),
            "vendor_data": str(check_id),
            "callback": callback,
        },
    )
    session, url = answer.get("session_id"), answer.get("url")
    if (
        not isinstance(session, str)
        or not isinstance(url, str)
        or not url.startswith(config.host() + "/")
    ):
        raise ProviderError(
            "unexpected answer"
        )  # never redirect a member to an address the provider did not own
    return session, url


def delete_session(session_id):
    """Delete the provider's copy of a session (its images and data) right after the outcome is kept."""
    _call("DELETE", f"/v2/session/{session_id}/delete/")
