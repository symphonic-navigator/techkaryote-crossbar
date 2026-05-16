import io
import json
import logging

from crossbar.observability.logging import configure_logging, get_logger


def test_logger_emits_json_with_metadata_only():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    configure_logging(level="INFO", debug_log_content=False)
    log = get_logger("test")
    log.info("upstream_call", upstream="anthropic", model="claude-sonnet-4-6", tokens=42)

    output = stream.getvalue().strip().splitlines()[-1]
    record = json.loads(output)
    assert record["event"] == "upstream_call"
    assert record["upstream"] == "anthropic"
    assert record["tokens"] == 42
    assert record["level"] == "info"


def test_logger_redacts_content_keys():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    configure_logging(level="INFO", debug_log_content=False)
    log = get_logger("test")
    log.info("event", content="should-be-stripped", upstream="anthropic")

    output = stream.getvalue().strip().splitlines()[-1]
    record = json.loads(output)
    assert record["content"] == "<redacted>"
    assert record["upstream"] == "anthropic"


def test_logger_keeps_content_when_debug_enabled():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    configure_logging(level="INFO", debug_log_content=True)
    log = get_logger("test")
    log.info("event", content="real-content", upstream="anthropic")

    output = stream.getvalue().strip().splitlines()[-1]
    record = json.loads(output)
    assert record["content"] == "real-content"
