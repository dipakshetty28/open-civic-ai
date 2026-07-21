from __future__ import annotations

import logging
import re
import sys
from typing import Any, cast

import structlog

_SECRET_PATTERN = re.compile(
    r"(?i)(authorization|api[_-]?key|secret|token|password)\s*[=:]\s*[^\s,;]+"
)


def _redact(_: Any, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    for key, value in list(event_dict.items()):
        lowered = str(key).lower()
        if any(
            part in lowered for part in ("authorization", "secret", "token", "password", "api_key")
        ):
            event_dict[key] = "[REDACTED]"
        elif isinstance(value, str):
            event_dict[key] = _SECRET_PATTERN.sub(r"\1=[REDACTED]", value)
    return event_dict


def configure_logging(level: str = "INFO", json_logs: bool = True) -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level.upper())
    processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _redact,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    processors.append(
        structlog.processors.JSONRenderer() if json_logs else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level.upper())),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "open_civic") -> structlog.stdlib.BoundLogger:
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))
