from crossbar.upstreams.anthropic.translate_error import translate_error


def test_authentication_error():
    event = translate_error(
        status_code=401,
        body={"type": "error", "error": {"type": "authentication_error", "message": "invalid key"}},
    )
    assert event.category == "auth_failed"
    assert event.upstream is not None
    assert event.upstream.status == 401


def test_rate_limit_error_with_retry_after():
    event = translate_error(
        status_code=429,
        body={"type": "error", "error": {"type": "rate_limit_error", "message": "slow"}},
        retry_after=42,
    )
    assert event.category == "rate_limited"
    assert event.retry_after_seconds == 42


def test_overloaded_error_maps_to_upstream_error():
    event = translate_error(
        status_code=529,
        body={"type": "error", "error": {"type": "overloaded_error", "message": "busy"}},
    )
    assert event.category == "upstream_error"


def test_invalid_request_with_context_too_long():
    event = translate_error(
        status_code=400,
        body={
            "type": "error",
            "error": {"type": "invalid_request_error", "message": "input length exceeds context"},
        },
    )
    assert event.category == "context_too_long"


def test_invalid_request_other_maps_to_upstream_error():
    event = translate_error(
        status_code=400,
        body={
            "type": "error",
            "error": {"type": "invalid_request_error", "message": "something else"},
        },
    )
    assert event.category == "upstream_error"
