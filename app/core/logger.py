import json
import logging
import logging.handlers
import re
import threading
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings

REDACTED = "[REDACTED]"
TRUNCATED = "… [truncado]"

# Claves cuyo valor nunca debe llegar al fichero ni al panel de debug.
_SECRET_SUFFIXES = (
    "apikey",
    "password",
    "passwd",
    "token",
    "authorization",
    "cookie",
    "privatekey",
    "accesskey",
    "credential",
    "credentials",
)
# Tokens con prefijo conocido (OpenAI, OpenRouter, Groq, Langfuse, AWS).
_SECRET_VALUE_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_\-]{8,}|gsk_[A-Za-z0-9_\-]{8,}"
    r"|pk-lf-[A-Za-z0-9_\-]{8,}|sk-lf-[A-Za-z0-9_\-]{8,}"
    r"|AKIA[0-9A-Z]{16})\b"
)
_BEARER_RE = re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._\-]{8,}")
# `api_key=...`, `"token": "..."`, etc., incluso dentro de un prompt.
_ASSIGNMENT_RE = re.compile(
    r"(?i)\b([a-z0-9_-]*(?:api[_-]?key|secret|password|passwd|token(?!s)"
    r"|authorization|cookie)[a-z0-9_-]*\s*[=:]\s*)"
    r"([\"']?)([^\s\"',;}\]]+)(\2)"
)


def _is_sensitive_key(key: object) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
    return (
        "secret" in normalized
        or normalized.endswith(_SECRET_SUFFIXES)
    )


def _redact(value: Any, max_chars: int) -> Any:
    if isinstance(value, dict):
        return {
            key: REDACTED if _is_sensitive_key(key) else _redact(item, max_chars)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item, max_chars) for item in value]
    if not isinstance(value, str):
        return value

    text = _SECRET_VALUE_RE.sub(REDACTED, value)
    text = _BEARER_RE.sub(lambda match: match.group(1) + REDACTED, text)
    text = _ASSIGNMENT_RE.sub(
        lambda match: (
            match.group(1) + match.group(2) + REDACTED + match.group(2)
        ),
        text,
    )
    if max_chars > 0 and len(text) > max_chars:
        text = text[:max_chars] + TRUNCATED
    return text


def redact(value: Any, max_chars: int | None = None) -> Any:
    """Sustituye claves/tokens sensibles y recorta valores largos.

    Recorre dicts y listas; las claves como `api_key`, `Authorization` o
    `password` se reemplazan enteras. En cadenas también se tapan tokens con
    prefijo conocido, cabeceras `Bearer` y asignaciones `clave=valor`.
    """
    limit = settings.LOG_PAYLOAD_MAX_CHARS if max_chars is None else max_chars
    return _redact(value, limit)


class DailyFileHandler(logging.handlers.RotatingFileHandler):
    """Rota cada día y, dentro del día, cuando supera el tamaño configurado."""

    def __init__(
        self,
        logs_dir: Path,
        max_bytes: int | None = None,
        backup_count: int | None = None,
    ):
        self.logs_dir = logs_dir
        self.current_date = datetime.now().date()
        super().__init__(
            self._path(self.current_date),
            maxBytes=(
                settings.LOG_MAX_BYTES if max_bytes is None else max_bytes
            ),
            backupCount=(
                settings.LOG_BACKUP_COUNT
                if backup_count is None
                else backup_count
            ),
            encoding="utf-8",
        )

    @staticmethod
    def _filename(day: date) -> str:
        return f"{day:%Y_%m_%d}_harness.log"

    def _path(self, day: date) -> str:
        return str((self.logs_dir / self._filename(day)).resolve())

    def emit(self, record):
        message = record.getMessage()
        redacted = redact(message)
        if redacted != message:
            # El mismo record llega al collector: dejarlo ya limpio.
            record.msg = redacted
            record.args = ()
        today = datetime.now().date()
        with self.lock:
            if today != self.current_date:
                self.close()
                self.current_date = today
                self.baseFilename = self._path(today)
                self.stream = self._open()
            super().emit(record)


logger = logging.getLogger("agent_harness")
logger.setLevel(settings.LOG_LEVEL)
logger.propagate = False  # 🔥 Evita que se propague al root logger (y a stderr)

# 1. File handler (always saves everything)
log_file = settings.log_file  # 🔥 Ruta diaria centralizada

file_handler = DailyFileHandler(settings.logs_dir)
file_handler.setFormatter(logging.Formatter(
    '[%(asctime)s] [%(levelname)s] %(message)s', datefmt='%H:%M:%S'))
logger.addHandler(file_handler)

# 2. Memory handler for the Debug Panel


class DebugEventCollector(logging.Handler):
    def __init__(self, max_events: int = 50):
        super().__init__()
        self.max_events = max_events
        self._lock = threading.Lock()
        self.events: list[dict[str, Any]] = []
        self.agent_flow: list[dict[str, Any]] = []

    def _append(self, target: list[dict[str, Any]], event: dict[str, Any]) -> None:
        with self._lock:
            target.append(event)
            if len(target) > self.max_events:
                del target[:-self.max_events]

    def snapshot_events(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.events)

    def snapshot_agent_flow(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.agent_flow)

    def emit(self, record):
        # 🔥 Detectar eventos especiales de A2A
        if record.name == "agent_flow":
            self._append(self.agent_flow, {
                "timestamp": datetime.fromtimestamp(record.created).strftime("%H:%M:%S"),
                "agent": getattr(record, "agent_name", "unknown"),
                "action": getattr(record, "action", "unknown"),
            })
            return

        if record.levelno >= logging.DEBUG:
            msg = record.getMessage()
            payload = redact(msg)
            summary = payload

            # Try to extract the model if it's a JSON request
            try:
                if msg.strip().startswith("{"):
                    parsed = json.loads(msg)
                    if isinstance(parsed, dict):
                        parsed = redact(parsed)
                        summary = "JSON Payload"
                        if parsed.get("hook") == "handler":
                            summary = (
                                f"🪝 {parsed.get('event', '?')} · "
                                f"{parsed.get('type', '?')} · "
                                f"{parsed.get('status', '?')} · "
                                f"{parsed.get('duration_ms', '?')}ms"
                            )
                            if parsed.get("matcher"):
                                summary += f" · [{parsed['matcher']}]"
                        elif parsed.get("hook") == "emit":
                            summary = (
                                f"🪝 emit · {parsed.get('event', '?')} · "
                                f"{parsed.get('handlers', '?')} handlers · "
                                f"{parsed.get('duration_ms', '?')}ms"
                            )
                            if parsed.get("parallel"):
                                summary += " · parallel"
                        elif "model" in parsed and "messages" in parsed:
                            # 🔥 Extraemos el último mensaje del usuario
                            user_msg = ""
                            for m in reversed(parsed["messages"]):
                                if m["role"] == "user":
                                    content = m.get("content", "")
                                    if isinstance(content, list):
                                        # Multimodal: buscamos el texto
                                        for c in content:
                                            if c.get("type") == "text":
                                                user_msg = c.get("text", "")
                                                break
                                    else:
                                        user_msg = content
                                    break

                            summary = (
                                f"LLM Request ({parsed['model']}): "
                                f"{user_msg[:60]}..."
                            )
                        payload = json.dumps(parsed, indent=2, ensure_ascii=False)
            except Exception:
                pass

            self._append(self.events, {
                "timestamp": datetime.fromtimestamp(record.created).strftime("%H:%M:%S"),
                "type": record.levelname,
                "summary": summary,
                "payload": payload
            })


# Global collector instance
debug_collector = DebugEventCollector()
logger.addHandler(debug_collector)


# # Handler para stdout (útil para scripts)
# stream_handler = logging.StreamHandler()
# stream_handler.setFormatter(logging.Formatter(
#     '[%(asctime)s] [%(levelname)s] %(message)s', datefmt='%H:%M:%S'))
# logger.addHandler(stream_handler)


def get_debug_events():
    """Returns a copy of the captured debug events."""
    return debug_collector.snapshot_events()


def log_agent_flow(agent_name: str, action: str):
    """Emite un evento de flujo de agente al panel y al fichero de log."""
    record = logging.LogRecord(
        name="agent_flow",
        level=logging.INFO,
        pathname=__file__,
        lineno=0,
        msg=f"{agent_name}:{action}",
        args=(),
        exc_info=None,
    )
    record.agent_name = agent_name
    record.action = action
    logger.handle(record)


def get_agent_flow():
    """Devuelve una copia del flujo de agentes para el panel de debug."""
    return debug_collector.snapshot_agent_flow()
