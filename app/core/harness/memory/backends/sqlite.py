import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from app.core.config import settings
from app.core.harness.memory.base import MemoryStore, MemoryEntry


class SQLiteStore(MemoryStore):
    def __init__(self, db_path: str | None = None):
        if db_path is None:
            db_path = str(settings.memory_db)  # 🔥 Usa la ruta centralizada
        self.db_path = db_path
        # Igual que VectorStore y PermissionGate: la ruta puede ser relativa
        # y el directorio no existir si el CWD cambió tras importar settings.
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self._init_db()

    def _init_db(self):
        self.conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS memories 
            USING fts5(key, value, kind, timestamp)
        """)
        # Tabla auxiliar para TTL por clave
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS memory_ttl (
                key TEXT PRIMARY KEY,
                ttl_seconds INTEGER
            )
        """)
        self.conn.commit()

    async def save(self, entry: MemoryEntry) -> None:
        # FTS5 no soporta UNIQUE en key: borramos antes de insertar
        self.conn.execute("DELETE FROM memories WHERE key = ?", (entry.key,))
        self.conn.execute(
            "INSERT INTO memories (key, value, kind, timestamp) VALUES (?, ?, ?, ?)",
            (entry.key, entry.value, entry.kind, entry.timestamp.isoformat()),
        )
        # Guardar TTL por clave
        self.conn.execute(
            "DELETE FROM memory_ttl WHERE key = ?", (entry.key,))
        if entry.ttl_seconds is not None:
            self.conn.execute(
                "INSERT INTO memory_ttl (key, ttl_seconds) VALUES (?, ?)",
                (entry.key, entry.ttl_seconds),
            )
        self.conn.commit()

    async def recall(self, query: str, limit: int = 5) -> list[MemoryEntry]:
        """Busca entradas que contengan todas las palabras de la consulta.

        Cada token se cita por separado y se unen con AND implícito: FTS5 no
        interpreta operadores como `OR` o `-` y el orden de las palabras deja
        de importar. Una consulta sin tokens devuelve una lista vacía.
        Las entradas expiradas por TTL se filtran.
        """
        if limit <= 0:
            return []
        tokens = re.findall(r"[^\W_]+", query, re.UNICODE)
        if not tokens:
            return []
        match_expr = " ".join(
            '"' + token.replace('"', '""') + '"' for token in tokens)
        cursor = self.conn.execute(
            'SELECT key, value, kind, timestamp FROM memories WHERE memories MATCH ? LIMIT ?',
            (match_expr, limit),
        )
        results = [
            MemoryEntry(
                key=k, value=v, kind=kd, timestamp=datetime.fromisoformat(ts)
            )
            for k, v, kd, ts in cursor.fetchall()
        ]
        return self._filter_expired(results)

    def _filter_expired(self, entries: list[MemoryEntry]) -> list[MemoryEntry]:
        """Filtra las entradas expiradas por TTL consultando la tabla memory_ttl."""
        if not entries:
            return []
        now = datetime.now()
        valid = []
        for entry in entries:
            if entry.ttl_seconds is not None:
                continue
            # Buscar TTL en la tabla auxiliar
            row = self.conn.execute(
                "SELECT ttl_seconds FROM memory_ttl WHERE key = ?",
                (entry.key,),
            ).fetchone()
            if row is not None and row[0] is not None:
                entry.ttl_seconds = row[0]
            if entry.is_expired():
                continue
            valid.append(entry)
        return valid

    def preamble(self, limit: int = 5) -> str:
        cursor = self.conn.execute(
            "SELECT key, value FROM memories ORDER BY rowid DESC LIMIT ?", (
                limit,)
        )
        results = cursor.fetchall()
        if not results:
            return ""
        lines = ["# Long-Term Memory Summary (SQLite)\n"]
        for k, v in results:
            lines.append(f"- **{k}**: {v}")
        return "\n".join(lines)

    async def clear(self) -> None:
        self.conn.execute("DELETE FROM memories")
        self.conn.commit()

    async def get_all(self) -> list[MemoryEntry]:
        """Devuelve todas las entradas de memoria (sin expiradas)."""
        cursor = self.conn.execute(
            "SELECT key, value, kind, timestamp FROM memories ORDER BY rowid"
        )
        results = [
            MemoryEntry(key=k, value=v, kind=kd,
                        timestamp=datetime.fromisoformat(ts))
            for k, v, kd, ts in cursor.fetchall()
        ]
        return self._filter_expired(results)

    async def expire_expired(self) -> None:
        """Elimina las entradas expiradas por TTL de la base de datos."""
        now = datetime.now()
        cursor = self.conn.execute(
            "SELECT m.key, m.timestamp, t.ttl_seconds FROM memories m "
            "JOIN memory_ttl t ON m.key = t.key"
        )
        keys_to_delete = []
        for key, ts_str, ttl_seconds in cursor.fetchall():
            if ttl_seconds is not None:
                ts = datetime.fromisoformat(ts_str)
                if now > ts + timedelta(seconds=ttl_seconds):
                    keys_to_delete.append(key)
        if keys_to_delete:
            for key in keys_to_delete:
                self.conn.execute("DELETE FROM memories WHERE key = ?", (key,))
                self.conn.execute("DELETE FROM memory_ttl WHERE key = ?", (key,))
            self.conn.commit()
