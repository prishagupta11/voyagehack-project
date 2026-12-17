from contextvars import ContextVar
import json
import logging
from typing import Any

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
trip_id_var: ContextVar[str | None] = ContextVar("trip_id", default=None)


class JsonFormatter(logging.Formatter):
    """Structured single-line JSON log formatter without secrets or message bodies."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
            "trip_id": trip_id_var.get(),
        }
        for key in ("tool", "duration_ms", "ok"):
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val
        return json.dumps(payload, default=str)


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("travel_copilot")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def log_tool_call(name: str, duration_ms: float, ok: bool) -> None:
    logger = configure_logging()
    logger.info(
        "tool_call",
        extra={"tool": name, "duration_ms": round(duration_ms, 2), "ok": ok},
    )
