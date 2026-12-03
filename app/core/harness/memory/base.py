from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta

_UNSET = object()  # Centinela para distinguir "no especificado" de None explícito


@dataclass
class MemoryEntry:
    key: str
    value: str
    timestamp: datetime
    kind: str = "fact"  # "fact", "session_summary", "preference"
    ttl_seconds: int | None = _UNSET  # None = sin expiración; _UNSET = usar MEMORY_TTL_SECONDS

    def __post_init__(self):
        """Aplica TTL por defecto desde settings si no se especifica explícitamente."""
        if self.ttl_seconds is _UNSET:
            from app.core.config import settings
            self.ttl_seconds = settings.MEMORY_TTL_SECONDS

    def is_expired(self) -> bool:
        """Devuelve True si la entrada ha excedido su TTL."""
        if self.ttl_seconds is None:
            return False
        return datetime.now() > self.timestamp + timedelta(seconds=self.ttl_seconds)


class MemoryStore(ABC):
    """Interfaz abstracta para el almacenamiento de memoria."""

    @abstractmethod
    async def save(self, entry: MemoryEntry) -> None:
        """Guarda una entrada en la memoria."""
        ...

    @abstractmethod
    async def recall(self, query: str, limit: int = 5) -> list[MemoryEntry]:
        """Busca entradas que coincidan con la query."""
        ...

    @abstractmethod
    def preamble(self, limit: int = 5) -> str:
        """Devuelve el preámbulo para inyectar en el system prompt."""
        ...

    @abstractmethod
    async def clear(self) -> None:
        """Limpia toda la memoria."""
        ...

    # 🔥 Obtener todas las entradas (para migración)
    @abstractmethod
    async def get_all(self) -> list[MemoryEntry]: ...
