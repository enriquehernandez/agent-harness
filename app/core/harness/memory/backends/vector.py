import sqlite3
import sqlite_vec
from datetime import datetime, timedelta
from pathlib import Path
from fastembed import TextEmbedding
from app.core.harness.memory.base import MemoryStore, MemoryEntry
from app.core.config import settings
from app.core.logger import logger


class VectorStore(MemoryStore):
    """Backend de memoria con búsqueda semántica usando sqlite-vec + fastembed."""

    # Distancia L2 máxima (embeddings normalizados): por encima se considera
    # ruido y no se devuelve, aunque el KNN tenga hueco hasta `limit`.
    MAX_DISTANCE = 0.85
    _model = None  # Singleton para no recargar el modelo

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or settings.vector_db
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Cargamos el modelo de embeddings (ONNX)
        if VectorStore._model is None:
            logger.info(
                "Cargando modelo de embeddings (fastembed BAAI/bge-small-en-v1.5)...")
            VectorStore._model = TextEmbedding(
                model_name="BAAI/bge-small-en-v1.5")
        self.model = VectorStore._model

        # Conexión a SQLite y carga de sqlite-vec
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.enable_load_extension(True)
        sqlite_vec.load(self.conn)
        self.conn.enable_load_extension(False)

        self._init_db()

    def _init_db(self):
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE,
                    value TEXT,
                    kind TEXT,
                    timestamp TEXT,
                    ttl_seconds INTEGER
                )
            """)
            # Migración: añadir columna ttl_seconds si la tabla ya existía sin ella
            try:
                self.conn.execute("ALTER TABLE memories ADD COLUMN ttl_seconds INTEGER")
            except sqlite3.OperationalError:
                pass  # Ya existe la columna
            self.conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS vec_memories USING vec0(
                    memory_id INTEGER PRIMARY KEY,
                    embedding FLOAT[384]
                )
            """)

    def _embed(self, text: str) -> list[float]:
        if not text or not text.strip():
            # fastembed con "" puede dar vector cero o fallar; devolvemos vector cero
            return [0.0] * 384
        return list(self.model.embed([text]))[0].tolist()

    async def save(self, entry: MemoryEntry) -> None:
        embedding = self._embed(entry.value)

        with self.conn:
            cursor = self.conn.execute(
                """
                INSERT INTO memories (key, value, kind, timestamp, ttl_seconds)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value=excluded.value,
                    kind=excluded.kind,
                    timestamp=excluded.timestamp,
                    ttl_seconds=excluded.ttl_seconds
                RETURNING id
                """,
                (entry.key, entry.value, entry.kind,
                 entry.timestamp.isoformat(), entry.ttl_seconds),
            )
            row = cursor.fetchone()
            if not row:
                raise RuntimeError(
                    f"No se pudo guardar/actualizar la memoria '{entry.key}'")
            memory_id = row[0]

            self.conn.execute(
                "DELETE FROM vec_memories WHERE memory_id = ?", (memory_id,))
            self.conn.execute(
                "INSERT INTO vec_memories (memory_id, embedding) VALUES (?, ?)",
                (memory_id, sqlite_vec.serialize_float32(embedding)),
            )

    async def recall(self, query: str, limit: int = 5) -> list[MemoryEntry]:
        if limit <= 0 or not query.strip():
            return []
        query_embedding = self._embed(query)

        cursor = self.conn.execute("""
            SELECT m.key, m.value, m.kind, m.timestamp, m.ttl_seconds, v.distance
            FROM vec_memories v
            JOIN memories m ON m.id = v.memory_id
            WHERE v.embedding MATCH ? AND k = ?
            ORDER BY distance
        """, (sqlite_vec.serialize_float32(query_embedding), limit))

        results = []
        for row in cursor.fetchall():
            if row[5] > self.MAX_DISTANCE:
                break
            entry = MemoryEntry(
                key=row[0], value=row[1], kind=row[2],
                timestamp=datetime.fromisoformat(row[3]),
                ttl_seconds=row[4],
            )
            if entry.is_expired():
                continue
            results.append(entry)
        return results

    async def clear(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM memories")
            self.conn.execute("DELETE FROM vec_memories")

    async def get_all(self) -> list[MemoryEntry]:
        cursor = self.conn.execute(
            "SELECT key, value, kind, timestamp, ttl_seconds FROM memories")
        results = []
        for row in cursor.fetchall():
            entry = MemoryEntry(
                key=row[0], value=row[1], kind=row[2],
                timestamp=datetime.fromisoformat(row[3]),
                ttl_seconds=row[4],
            )
            if not entry.is_expired():
                results.append(entry)
        return results

    async def expire_expired(self) -> None:
        """Elimina las entradas expiradas por TTL de la base de datos."""
        now = datetime.now()
        cursor = self.conn.execute(
            "SELECT id, key, timestamp, ttl_seconds FROM memories WHERE ttl_seconds IS NOT NULL"
        )
        keys_to_delete = []
        for mem_id, key, ts_str, ttl_seconds in cursor.fetchall():
            if ttl_seconds is not None:
                ts = datetime.fromisoformat(ts_str)
                if now > ts + timedelta(seconds=ttl_seconds):
                    keys_to_delete.append((mem_id, key))
        if keys_to_delete:
            for mem_id, key in keys_to_delete:
                self.conn.execute(
                    "DELETE FROM memories WHERE key = ?", (key,))
                self.conn.execute(
                    "DELETE FROM vec_memories WHERE memory_id = ?", (mem_id,))
            self.conn.commit()

    def preamble(self, limit: int = 10) -> str:
        cursor = self.conn.execute(
            "SELECT key, value FROM memories ORDER BY timestamp DESC LIMIT ?", (
                limit,)
        )
        rows = cursor.fetchall()
        if not rows:
            return ""

        lines = ["Hechos recordados:"]
        for key, value in rows:
            lines.append(f"- {key}: {value}")
        return "\n".join(lines)
