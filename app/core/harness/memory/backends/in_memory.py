from collections import deque
from datetime import datetime
from app.core.harness.memory.base import MemoryStore, MemoryEntry


class InMemoryRingStore(MemoryStore):
    def __init__(self, capacity: int = 50):
        self.capacity = capacity
        self.entries: deque[MemoryEntry] = deque(maxlen=capacity)

    async def save(self, entry: MemoryEntry) -> None:
        self.entries.append(entry)

    def _filter_expired(self, entries: list[MemoryEntry]) -> list[MemoryEntry]:
        """Filtra las entradas expiradas por TTL."""
        return [e for e in entries if not e.is_expired()]

    async def recall(self, query: str, limit: int = 5) -> list[MemoryEntry]:
        if limit <= 0:
            return []
        results = [
            e for e in self.entries
            if query.lower() in e.key.lower() or query.lower() in e.value.lower()
        ]
        results = self._filter_expired(results)
        return results[-limit:]

    def preamble(self, limit: int = 5) -> str:
        if limit <= 0:
            return ""
        latest = self._filter_expired(list(self.entries))[-limit:]
        if not latest:
            return ""
        lines = ["# Short-Term Memory (In-Memory)\n"]
        for e in latest:
            lines.append(f"- **{e.key}**: {e.value}")
        return "\n".join(lines)

    async def clear(self) -> None:
        self.entries.clear()

    async def expire_expired(self) -> None:
        """Elimina las entradas expiradas por TTL."""
        self.entries = deque(
            [e for e in self.entries if not e.is_expired()],
            maxlen=self.capacity,
        )

    async def get_all(self) -> list[MemoryEntry]:
        """Devuelve todas las entradas de memoria (sin expiradas)."""
        return self._filter_expired(list(self.entries))
