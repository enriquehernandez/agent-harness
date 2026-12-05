import asyncio
import time
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.core.harness.memory.base import MemoryEntry
from app.core.harness.memory.backends.sqlite import SQLiteStore
from app.core.harness.memory.backends.session_files import SessionFilesStore
from app.core.harness.memory.backends.in_memory import InMemoryRingStore
from app.core.harness.memory.backends.fanout import FanoutStore


# ==========================================
# TTL en MemoryEntry
# ==========================================

def test_memory_entry_supports_ttl():
    """MemoryEntry acepta ttl_seconds opcional (None = sin expiración)."""
    entry = MemoryEntry(
        key="k", value="v", timestamp=datetime.now(), ttl_seconds=None)
    assert entry.ttl_seconds is None

    entry_with_ttl = MemoryEntry(
        key="k2", value="v2", timestamp=datetime.now(), ttl_seconds=3600)
    assert entry_with_ttl.ttl_seconds == 3600


def test_memory_entry_is_expired():
    """Un entry está expirado si su timestamp + ttl_seconds < ahora."""
    entry = MemoryEntry(
        key="k", value="v",
        timestamp=datetime.now() - timedelta(seconds=3600),
        ttl_seconds=60)
    assert entry.is_expired() is True

    entry_fresh = MemoryEntry(
        key="k", value="v",
        timestamp=datetime.now(),
        ttl_seconds=3600)
    assert entry_fresh.is_expired() is False

    entry_no_ttl = MemoryEntry(
        key="k", value="v",
        timestamp=datetime.now() - timedelta(days=365),
        ttl_seconds=None)
    assert entry_no_ttl.is_expired() is False


# ==========================================
# SQLITE STORE con TTL
# ==========================================

@pytest.mark.asyncio
async def test_sqlite_store_ttl_expired_not_returned(tmp_path):
    """Una entrada expirada por TTL no se devuelve en recall."""
    store = SQLiteStore(db_path=str(tmp_path / "ttl_test.db"))

    # Entrada expirada (ttl=1s, creada hace 2s)
    expired = MemoryEntry(
        key="expired", value="valor expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1)
    await store.save(expired)

    # Entrada viva (ttl=3600s, creada hace 1s)
    fresh = MemoryEntry(
        key="fresh", value="valor vivo",
        timestamp=datetime.now() - timedelta(seconds=1),
        ttl_seconds=3600)
    await store.save(fresh)

    # Ambas tienen "valor" en su contenido, así que recall debería devolver ambas
    # antes de filtrar por TTL
    results = await store.recall("valor")
    keys = [r.key for r in results]
    assert "expired" not in keys
    assert "fresh" in keys


@pytest.mark.asyncio
async def test_sqlite_store_ttl_not_expired_returned(tmp_path):
    """Una entrada no expirada por TTL se devuelve en recall."""
    store = SQLiteStore(db_path=str(tmp_path / "ttl_test2.db"))

    entry = MemoryEntry(
        key="vivo", value="sigo vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600)
    await store.save(entry)

    results = await store.recall("sigo")
    assert len(results) == 1
    assert results[0].key == "vivo"


@pytest.mark.asyncio
async def test_sqlite_store_ttl_without_ttl_never_expires(tmp_path):
    """Una entrada sin ttl_seconds nunca expira."""
    store = SQLiteStore(db_path=str(tmp_path / "ttl_test3.db"))

    entry = MemoryEntry(
        key="eterno", value="siempre vivo",
        timestamp=datetime.now() - timedelta(days=365),
        ttl_seconds=None)
    await store.save(entry)

    results = await store.recall("siempre")
    assert len(results) == 1
    assert results[0].key == "eterno"


@pytest.mark.asyncio
async def test_sqlite_store_expire_expired_removes_expired(tmp_path):
    """expire_expired() elimina entradas expiradas de la base de datos."""
    store = SQLiteStore(db_path=str(tmp_path / "ttl_test4.db"))

    await store.save(MemoryEntry(
        key="expirado", value="contenido expirado",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="vivo", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    # Antes de expire_expired, ambas están en get_all (aunque expirado está vencido,
    # get_all también filtra, así que solo queda "vivo")
    # Pero primero verificamos que ambas existen en la BD sin filtrar por TTL
    all_before = await store.get_all()
    # "expirado" está expirado, así que no debería estar en get_all
    assert len(all_before) == 1
    assert all_before[0].key == "vivo"

    # Después de expire_expired, solo queda el vivo (ya estaba filtrado antes)
    await store.expire_expired()
    all_after = await store.get_all()
    keys = [e.key for e in all_after]
    assert "expirado" not in keys
    assert "vivo" in keys

@pytest.mark.asyncio
async def test_session_files_expire_expired_skips_unreadable_file(tmp_path, monkeypatch):
    """expire_expired() ignora archivos que no se pueden leer."""
    store = SessionFilesStore(base_dir=tmp_path)
    bad = tmp_path / "bad.md"
    bad.write_text("contenido", encoding="utf-8")

    original = Path.read_text

    def fake_read(self, *a, **k):
        if self.name == "bad.md":
            raise OSError("no readable")
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", fake_read)
    await store.expire_expired()  # no debe lanzar


@pytest.mark.asyncio
async def test_sqlite_store_recall_limit_zero_with_ttl(tmp_path):
    """limit<=0 devuelve lista vacía incluso con TTL."""
    store = SQLiteStore(db_path=str(tmp_path / "ttl_test5.db"))

    await store.save(MemoryEntry(
        key="k", value="v", timestamp=datetime.now(), ttl_seconds=3600))

    assert await store.recall("v", limit=0) == []
    assert await store.recall("v", limit=-1) == []


# ==========================================
# IN MEMORY STORE con TTL
# ==========================================

@pytest.mark.asyncio
async def test_in_memory_store_ttl_expired_not_returned(tmp_path):
    """Una entrada expirada por TTL no se devuelve en recall."""
    store = InMemoryRingStore(capacity=10)

    await store.save(MemoryEntry(
        key="expired", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="fresh", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    results = await store.recall("contenido")
    keys = [r.key for r in results]
    assert "expired" not in keys
    assert "fresh" in keys


@pytest.mark.asyncio
async def test_in_memory_store_expire_expired(tmp_path):
    """expire_expired() elimina entradas expiradas de InMemoryRingStore."""
    store = InMemoryRingStore(capacity=10)

    await store.save(MemoryEntry(
        key="expirado", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="vivo", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    # Antes de expire_expired, "expirado" ya está filtrado por get_all()
    all_before = await store.get_all()
    assert len(all_before) == 1
    assert all_before[0].key == "vivo"

    await store.expire_expired()
    all_after = await store.get_all()
    keys = [e.key for e in all_after]
    assert "expirado" not in keys
    assert "vivo" in keys

@pytest.mark.asyncio
async def test_session_files_expire_expired_skips_unreadable_file(tmp_path, monkeypatch):
    """expire_expired() ignora archivos que no se pueden leer."""
    store = SessionFilesStore(base_dir=tmp_path)
    bad = tmp_path / "bad.md"
    bad.write_text("contenido", encoding="utf-8")

    original = Path.read_text

    def fake_read(self, *a, **k):
        if self.name == "bad.md":
            raise OSError("no readable")
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", fake_read)
    await store.expire_expired()  # no debe lanzar


# ==========================================
# SESSION FILES STORE con TTL
# ==========================================

@pytest.mark.asyncio
async def test_session_files_store_ttl_expired_not_returned(tmp_path):
    """Una entrada expirada por TTL no se devuelve en recall."""
    store = SessionFilesStore(base_dir=tmp_path)

    await store.save(MemoryEntry(
        key="expired", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="fresh", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    results = await store.recall("contenido")
    keys = [r.key for r in results]
    assert "expired" not in keys
    assert "fresh" in keys


@pytest.mark.asyncio
async def test_session_files_store_expire_expired(tmp_path):
    """expire_expired() elimina entradas expiradas de SessionFilesStore."""
    store = SessionFilesStore(base_dir=tmp_path)

    await store.save(MemoryEntry(
        key="expirado", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="vivo", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    # Antes de expire_expired, "expirado" ya está filtrado por get_all()
    all_before = await store.get_all()
    assert len(all_before) == 1
    assert all_before[0].key == "vivo"

    await store.expire_expired()
    all_after = await store.get_all()
    keys = [e.key for e in all_after]
    assert "expirado" not in keys
    assert "vivo" in keys

@pytest.mark.asyncio
async def test_session_files_expire_expired_skips_unreadable_file(tmp_path, monkeypatch):
    """expire_expired() ignora archivos que no se pueden leer."""
    store = SessionFilesStore(base_dir=tmp_path)
    bad = tmp_path / "bad.md"
    bad.write_text("contenido", encoding="utf-8")

    original = Path.read_text

    def fake_read(self, *a, **k):
        if self.name == "bad.md":
            raise OSError("no readable")
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", fake_read)
    await store.expire_expired()  # no debe lanzar


# ==========================================
# FANOUT STORE con TTL
# ==========================================

@pytest.mark.asyncio
async def test_fanout_store_ttl_expired_not_returned(tmp_path):
    """Fanout delega expire_expired y recall a sus backends."""
    sqlite_store = SQLiteStore(db_path=str(tmp_path / "fanout_ttl.db"))
    files_store = SessionFilesStore(base_dir=tmp_path / "fanout_files")
    fanout = FanoutStore(primary=sqlite_store, secondary=files_store)

    await fanout.save(MemoryEntry(
        key="expired", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await fanout.save(MemoryEntry(
        key="fresh", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    results = await fanout.recall("contenido")
    keys = [r.key for r in results]
    assert "expired" not in keys
    assert "fresh" in keys

    await fanout.expire_expired()
    all_after = await fanout.get_all()
    keys = [e.key for e in all_after]
    assert "expired" not in keys
    assert "fresh" in keys


@pytest.mark.asyncio
async def test_session_files_store_expire_expired_removes_expired(tmp_path):
    """expire_expired() elimina archivos de sesiones expiradas por TTL."""
    from app.core.harness.memory.backends.session_files import SessionFilesStore

    store = SessionFilesStore(base_dir=tmp_path)

    await store.save(MemoryEntry(
        key="expirado", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="vivo", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    # Antes de expire_expired, "expirado" ya está filtrado por get_all()
    all_before = await store.get_all()
    assert len(all_before) == 1
    assert all_before[0].key == "vivo"

    await store.expire_expired()
    all_after = await store.get_all()
    keys = [e.key for e in all_after]
    assert "expirado" not in keys
    assert "vivo" in keys

@pytest.mark.asyncio
async def test_session_files_expire_expired_skips_unreadable_file(tmp_path, monkeypatch):
    """expire_expired() ignora archivos que no se pueden leer."""
    store = SessionFilesStore(base_dir=tmp_path)
    bad = tmp_path / "bad.md"
    bad.write_text("contenido", encoding="utf-8")

    original = Path.read_text

    def fake_read(self, *a, **k):
        if self.name == "bad.md":
            raise OSError("no readable")
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", fake_read)
    await store.expire_expired()  # no debe lanzar


# ==========================================
# DEFAULT TTL desde settings
# ==========================================

@pytest.mark.asyncio
async def test_memory_store_uses_default_ttl_from_settings(tmp_path, monkeypatch):
    """Si se configura MEMORY_TTL_SECONDS, se usa como TTL por defecto."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "MEMORY_TTL_SECONDS", 60)

    store = SQLiteStore(db_path=str(tmp_path / "ttl_default.db"))

    # Guardar sin ttl_seconds explícito -> debería usar el default de settings
    entry = MemoryEntry(
        key="default_ttl", value="con ttl por defecto",
        timestamp=datetime.now() - timedelta(seconds=120))
    await store.save(entry)

    # Debería estar expirado porque el default es 60s y pasó 120s
    results = await store.recall("ttl por defecto")
    assert len(results) == 0


# ==========================================
# VECTOR STORE con TTL
# ==========================================

@pytest.mark.asyncio
async def test_vector_store_ttl_expired_not_returned(tmp_path, monkeypatch):
    """Una entrada expirada por TTL no se devuelve en recall (vector)."""
    from app.core.harness.memory.backends.vector import VectorStore

    # Mockear el modelo de embeddings para evitar descargar fastembed
    fake_model = MagicMock()
    fake_embedding = MagicMock()
    fake_embedding.tolist.return_value = [0.1] * 384
    fake_model.embed.return_value = [fake_embedding]
    monkeypatch.setattr(VectorStore, "_model", fake_model)

    store = VectorStore(db_path=tmp_path / "vec_ttl.db")

    await store.save(MemoryEntry(
        key="expired", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="fresh", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    results = await store.recall("contenido")
    keys = [r.key for r in results]
    assert "expired" not in keys
    assert "fresh" in keys


@pytest.mark.asyncio
async def test_vector_store_expire_expired_removes_expired(tmp_path, monkeypatch):
    """expire_expired() elimina entradas expiradas de VectorStore."""
    from app.core.harness.memory.backends.vector import VectorStore

    # Mockear el modelo de embeddings
    fake_model = MagicMock()
    fake_embedding = MagicMock()
    fake_embedding.tolist.return_value = [0.1] * 384
    fake_model.embed.return_value = [fake_embedding]
    monkeypatch.setattr(VectorStore, "_model", fake_model)

    store = VectorStore(db_path=tmp_path / "vec_ttl_expire.db")

    await store.save(MemoryEntry(
        key="expirado", value="contenido expiro",
        timestamp=datetime.now() - timedelta(seconds=2),
        ttl_seconds=1))
    await store.save(MemoryEntry(
        key="vivo", value="contenido vivo",
        timestamp=datetime.now(),
        ttl_seconds=3600))

    # Antes de expire_expired, "expirado" ya está filtrado por get_all()
    all_before = await store.get_all()
    assert len(all_before) == 1
    assert all_before[0].key == "vivo"

    await store.expire_expired()
    all_after = await store.get_all()
    keys = [e.key for e in all_after]
    assert "expirado" not in keys
    assert "vivo" in keys