from crossbar.core.errors import build_error, UpstreamRawError


def test_build_error_minimal():
    event = build_error(category="auth_failed", message="bad key")
    assert event.type == "error"
    assert event.category == "auth_failed"
    assert event.message == "bad key"
    assert event.upstream is None


def test_build_error_with_upstream():
    event = build_error(
        category="rate_limited",
        message="slow down",
        retry_after_seconds=30,
        upstream=UpstreamRawError(status=429, body='{"x":1}'),
    )
    assert event.retry_after_seconds == 30
    assert event.upstream is not None
    assert event.upstream.status == 429
