from crossbar.config import Settings


def test_settings_defaults():
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.log_level == "INFO"
    assert settings.debug_log_content is False
    assert settings.cors_origins == ["*"]
    assert settings.upstream_timeout_seconds == 300
    assert settings.probe_cache_ttl_seconds == 60
    assert settings.redis_url is None


def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("CROSSBAR_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("CROSSBAR_DEBUG_LOG_CONTENT", "1")
    monkeypatch.setenv("CROSSBAR_CORS_ORIGINS", "https://a.example,https://b.example")
    monkeypatch.setenv("CROSSBAR_UPSTREAM_TIMEOUT", "120")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.log_level == "DEBUG"
    assert settings.debug_log_content is True
    assert settings.cors_origins == ["https://a.example", "https://b.example"]
    assert settings.upstream_timeout_seconds == 120
