import pytest
from open_civic_domain.config import Settings
from pydantic import ValidationError


def test_production_rejects_local_dependencies() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="prod",
        )


def test_local_configuration_is_explicit() -> None:
    settings = Settings(
        _env_file=None,
        environment="local",
    )

    assert settings.auth_mode == "development"
    assert settings.secret_backend == "local"
    assert settings.object_store_backend == "local"
    assert settings.queue_backend == "memory"
    assert settings.model_provider == "local"
    assert settings.embedding_provider == "local"
    assert settings.otel_exporter_otlp_endpoint is None
