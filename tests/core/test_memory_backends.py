import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime

from app.tools.memory import MemorySaveTool, MemoryRecallTool
from app.core.harness.memory.base import MemoryEntry

from app.core.harness.memory.base import MemoryEntry
from app.core.harness.memory.backends.sqlite import SQLiteStore
from app.core.harness.memory.backends.session_files import SessionFilesStore
from app.core.harness.memory.backends.in_memory import InMemoryRingStore
from app.core.harness.memory.backends.fanout import FanoutStore


@pytest.fixture
def sample_entries():
    return [
        MemoryEntry(key="test1", value="Hello world",
                    timestamp=datetime.now(), kind="fact"),
        MemoryEntry(key="test2", value="Python is great",
                    timestamp=datetime.now(), kind="fact"),
    ]


# ==========================================
# SQLITE STORE
# ==========================================

@pytest.mark.asyncio
async def test_sqlite_store(tmp_path):
    store = SQLiteStore(db_path=str(tmp_path / "test.db"))
    entry = MemoryEntry(key="test", value="Hello world",
                        timestamp=datetime.now())
    await store.save(entry)

    results = await store.recall("Hello")
    assert len(results) == 1
    assert results[0].key == "test"

    preamble = store.preamble()
    assert "test" in preamble

    await store.clear()
    assert len(await store.recall("Hello")) == 0


@pytest.mark.asyncio
async def test_sqlite_recall_matches_all_terms_in_any_order(tmp_path):
    """La búsqueda exige todas las palabras, sin orden ni frase exacta."""
    store = SQLiteStore(db_path=str(tmp_path / "tokens.db"))
    await store.save(MemoryEntry(
        key="lenguaje", value="Hello world de Python",
        timestamp=datetime.now()))

    assert [e.key for e in await store.recall("Python Hello")] == ["lenguaje"]
    assert [e.key for e in await store.recall("world Python")] == ["lenguaje"]
    assert await store.recall("Python inexistente") == []


@pytest.mark.asyncio
async def test_sqlite_recall_neutralizes_fts5_syntax(tmp_path):
    """Comillas y operadores FTS5 no lanzan ni alteran la búsqueda."""
    store = SQLiteStore(db_path=str(tmp_path / "syntax.db"))
    await store.save(MemoryEntry(
        key="k", value="Hello world", timestamp=datetime.now()))

    assert await store.recall('Hello" OR inexistente') == []
    assert await store.recall('"') == []
    assert await store.recall("   ") == []
    assert await store.recall("Hello", limit=0) == []


def test_sqlite_store_creates_missing_parent_directory(tmp_path):
    """El backend crea su directorio, igual que VectorStore."""
    db_path = tmp_path / "nuevo" / "anidado" / "memory.db"
    assert not db_path.parent.exists()

    store = SQLiteStore(db_path=str(db_path))

    assert db_path.exists()
    assert store.db_path == str(db_path)


def test_sqlite_store_with_relative_settings_path_survives_chdir(
        tmp_path, monkeypatch):
    """Tras `chdir(tmp_path)`, `.harness/memory.db` no existe todavía."""
    from app.core.config import settings
    monkeypatch.chdir(tmp_path)

    SQLiteStore()

    assert (tmp_path / ".harness" / "memory.db").exists()
    assert settings.memory_db == settings.DATA_DIR / "memory.db"


# ==========================================
# SESSION FILES STORE
# ==========================================

@pytest.mark.asyncio
async def test_session_files_store(tmp_path):
    store = SessionFilesStore(base_dir=tmp_path)
    entry = MemoryEntry(key="test", value="Hello world",
                        timestamp=datetime.now())
    await store.save(entry)

    # Verificamos que se creó el archivo
    assert (tmp_path / "test.md").exists()
    assert (tmp_path / "summary.md").exists()

    results = await store.recall("Hello")
    assert len(results) == 1
    assert results[0].key == "test"

    preamble = store.preamble()
    assert "test" in preamble

    await store.clear()
    assert len(await store.recall("Hello")) == 0


# ==========================================
# IN MEMORY STORE
# ==========================================

@pytest.mark.asyncio
async def test_in_memory_store():
    store = InMemoryRingStore(capacity=3)

    # Guardamos 4 entradas (el ring buffer solo mantiene 3)
    for i in range(4):
        entry = MemoryEntry(
            key=f"test{i}", value=f"Value {i}", timestamp=datetime.now())
        await store.save(entry)

    # Verificamos que solo hay 3
    all_entries = await store.get_all()
    assert len(all_entries) == 3

    results = await store.recall("Value")
    assert len(results) <= 3

    preamble = store.preamble()
    assert "Value" in preamble

    await store.clear()
    assert len(await store.get_all()) == 0


@pytest.mark.asyncio
async def test_in_memory_recall_limit_zero_returns_empty():
    """`limit=0` no devuelve todo: el contrato es un máximo de resultados."""
    store = InMemoryRingStore()
    for i in range(3):
        await store.save(MemoryEntry(
            key=f"k{i}", value=f"Value {i}", timestamp=datetime.now()))

    assert await store.recall("Value", limit=0) == []
    assert await store.recall("Value", limit=-1) == []
    assert [e.key for e in await store.recall("Value", limit=1)] == ["k2"]


def test_in_memory_preamble_limit_zero_returns_empty():
    """El preámbulo tampoco ignora un límite no positivo."""
    store = InMemoryRingStore()
    for i in range(3):
        store.entries.append(MemoryEntry(
            key=f"k{i}", value=f"Value {i}", timestamp=datetime.now()))

    assert store.preamble(limit=0) == ""
    assert "k2" in store.preamble(limit=1)


@pytest.mark.asyncio
async def test_session_files_recall_limit_zero_returns_empty(tmp_path):
    """Los backends de memoria comparten la semántica de `limit`."""
    store = SessionFilesStore(base_dir=tmp_path)
    await store.save(MemoryEntry(
        key="k", value="Value", timestamp=datetime.now()))

    assert await store.recall("Value", limit=0) == []
    assert await store.recall("Value", limit=-1) == []


# ==========================================
# FANOUT STORE
# ==========================================

@pytest.mark.asyncio
async def test_fanout_store(tmp_path):
    # Creamos dos stores
    sqlite_store = SQLiteStore(db_path=str(tmp_path / "test.db"))
    files_store = SessionFilesStore(base_dir=tmp_path / "files")

    # Los combinamos
    fanout = FanoutStore(primary=sqlite_store, secondary=files_store)

    entry = MemoryEntry(key="test", value="Hello world",
                        timestamp=datetime.now())
    await fanout.save(entry)

    # Verificamos que se guardó en ambos
    assert len(await sqlite_store.recall("Hello")) == 1
    assert len(await files_store.recall("Hello")) == 1

    # Verificamos que el preamble funciona
    preamble = fanout.preamble()
    assert "test" in preamble

    # Limpiamos
    await fanout.clear()
    assert len(await sqlite_store.recall("Hello")) == 0
    assert len(await files_store.recall("Hello")) == 0


# ==========================================
# FACTORY
# ==========================================

def test_memory_factory():
    from app.core.harness.memory.factory import create_memory_store

    # SQLite
    store = create_memory_store("sqlite")
    assert isinstance(store, SQLiteStore)

    # Files
    store = create_memory_store("files")
    assert isinstance(store, SessionFilesStore)

    # Memory
    store = create_memory_store("memory")
    assert isinstance(store, InMemoryRingStore)

    # Desconocido
    with pytest.raises(ValueError, match="Backend desconocido"):
        create_memory_store("unknown")


def test_fanout_initialization():
    from app.core.harness.memory.backends.fanout import FanoutStore
    from app.core.harness.memory.backends.sqlite import SQLiteStore
    from app.core.harness.memory.backends.session_files import SessionFilesStore

    store = FanoutStore(primary=SQLiteStore(), secondary=SessionFilesStore())
    assert store.primary is not None
    assert store.secondary is not None


@pytest.mark.asyncio
async def test_in_memory_preamble_empty():
    from app.core.harness.memory.backends.in_memory import InMemoryRingStore
    store = InMemoryRingStore()
    assert store.preamble() == ""


@pytest.mark.asyncio
async def test_session_files_get_all(tmp_path):
    from app.core.harness.memory.backends.session_files import SessionFilesStore
    store = SessionFilesStore(base_dir=tmp_path)

    # Guardamos varias entradas
    await store.save(MemoryEntry(key="a", value="1", timestamp=datetime.now()))
    await store.save(MemoryEntry(key="b", value="2", timestamp=datetime.now()))

    all_entries = await store.get_all()
    assert len(all_entries) == 2


@pytest.mark.asyncio
async def test_sqlite_get_all(tmp_path):
    from app.core.harness.memory.backends.sqlite import SQLiteStore
    store = SQLiteStore(db_path=str(tmp_path / "test.db"))

    await store.save(MemoryEntry(key="a", value="1", timestamp=datetime.now()))
    await store.save(MemoryEntry(key="b", value="2", timestamp=datetime.now()))

    all_entries = await store.get_all()
    assert len(all_entries) == 2


def test_factory_unknown():
    from app.core.harness.memory.factory import create_memory_store
    with pytest.raises(ValueError, match="Backend desconocido"):
        create_memory_store("unknown")


@pytest.mark.asyncio
async def test_memory_save_tool():
    """Cubre MemorySaveTool."""
    mock_store = MagicMock()
    mock_store.save = AsyncMock()

    tool = MemorySaveTool(store=mock_store)
    result = await tool.run(key="test", value="Hello world")

    assert result.success is True
    assert "Memory saved" in result.content
    mock_store.save.assert_called_once()


@pytest.mark.asyncio
async def test_memory_recall_tool_empty():
    """Cubre MemoryRecallTool sin resultados."""
    mock_store = MagicMock()
    mock_store.recall = AsyncMock(return_value=[])

    tool = MemoryRecallTool(store=mock_store)
    result = await tool.run(query="test")

    assert result.success is True
    assert "No memories found" in result.content


@pytest.mark.asyncio
async def test_memory_recall_tool_with_results():
    """Cubre MemoryRecallTool con resultados."""
    mock_store = MagicMock()
    mock_store.recall = AsyncMock(return_value=[
        MemoryEntry(key="test", value="Hello world", timestamp=datetime.now())
    ])

    tool = MemoryRecallTool(store=mock_store)
    result = await tool.run(query="test")

    assert result.success is True
    assert "Memories found" in result.content
    assert "Hello world" in result.content


@pytest.mark.asyncio
async def test_memory_save_tool_error():
    """Cubre el except de MemorySaveTool."""
    mock_store = MagicMock()
    mock_store.save = AsyncMock(side_effect=Exception("Save error"))

    tool = MemorySaveTool(store=mock_store)
    result = await tool.run(key="test", value="Hello")

    assert result.success is False
    assert "Save error" in result.error


@pytest.mark.asyncio
async def test_memory_recall_tool_error():
    """Cubre el except de MemoryRecallTool."""
    mock_store = MagicMock()
    mock_store.recall = AsyncMock(side_effect=Exception("Recall error"))

    tool = MemoryRecallTool(store=mock_store)
    result = await tool.run(query="test")

    assert result.success is False
    assert "Recall error" in result.error


@pytest.mark.asyncio
async def test_fanout_recall_and_get_all(tmp_path):
    from app.core.harness.memory.backends.fanout import FanoutStore
    from app.core.harness.memory.backends.sqlite import SQLiteStore
    from app.core.harness.memory.backends.session_files import SessionFilesStore
    from app.core.harness.memory.base import MemoryEntry
    from datetime import datetime

    sqlite = SQLiteStore(db_path=str(tmp_path / "test.db"))
    files = SessionFilesStore(base_dir=tmp_path / "files")
    fanout = FanoutStore(primary=sqlite, secondary=files)

    entry = MemoryEntry(key="test", value="Hello", timestamp=datetime.now())
    await fanout.save(entry)

    # Cubre recall
    results = await fanout.recall("Hello")
    assert len(results) == 1

    # Cubre get_all
    all_entries = await fanout.get_all()
    assert len(all_entries) == 1


@pytest.mark.asyncio
async def test_session_files_edge_cases(tmp_path):
    from app.core.harness.memory.backends.session_files import SessionFilesStore
    from app.core.harness.memory.base import MemoryEntry
    from datetime import datetime

    store = SessionFilesStore(base_dir=tmp_path)

    # Cubre preamble sin summary (línea 43)
    assert store.preamble() == ""

    # Cubre break del recall (línea 36)
    for i in range(10):
        await store.save(MemoryEntry(key=f"key{i}", value=f"Value {i}", timestamp=datetime.now()))

    results = await store.recall("Value", limit=1)
    assert len(results) == 1


@pytest.mark.asyncio
async def test_sqlite_preamble_empty(tmp_path):
    from app.core.harness.memory.backends.sqlite import SQLiteStore
    store = SQLiteStore(db_path=str(tmp_path / "test.db"))
    assert store.preamble() == ""


def test_factory_fanout():
    from app.core.harness.memory.factory import create_memory_store
    from app.core.harness.memory.backends.fanout import FanoutStore
    store = create_memory_store("fanout")
    assert isinstance(store, FanoutStore)


@pytest.mark.asyncio
async def test_vector_store_semantic_search(tmp_path):
    """Verifica que la búsqueda semántica encuentra sinónimos."""
    from app.core.harness.memory.backends.vector import VectorStore
    from app.core.harness.memory.base import MemoryEntry
    from datetime import datetime

    store = VectorStore(db_path=tmp_path / "test_vec.db")

    await store.save(MemoryEntry(
        key="lenguaje",
        value="El proyecto usa Python 3.11",
        kind="fact",
        timestamp=datetime.now()
    ))

    # Buscamos con un sinónimo ("lenguaje de programación")
    results = await store.recall("lenguaje de programación")

    assert len(results) > 0
    assert results[0].key == "lenguaje"
    assert "Python" in results[0].value


@pytest.mark.asyncio
async def test_vector_store_basic(tmp_path):
    """Cubre la rama básica de VectorStore."""
    from app.core.harness.memory.backends.vector import VectorStore
    from app.core.harness.memory.base import MemoryEntry
    from datetime import datetime

    store = VectorStore(db_path=tmp_path / "vec.db")

    # Guardar
    await store.save(MemoryEntry(
        key="k1", value="valor uno", kind="fact", timestamp=datetime.now()
    ))
    # Recall
    results = await store.recall("valor uno")
    assert len(results) > 0
    # Get all
    all_entries = await store.get_all()
    assert len(all_entries) == 1
    # Preamble
    assert "valor uno" in store.preamble()
    # Clear
    await store.clear()
    assert len(await store.get_all()) == 0


@pytest.mark.asyncio
async def test_session_files_parse_invalid_content(tmp_path):
    """Cubre _parse_memory_file cuando el contenido no tiene cabecera (línea 13)."""
    from app.core.harness.memory.backends.session_files import _parse_memory_file

    assert _parse_memory_file("contenido sin cabecera") is None
    assert _parse_memory_file("") is None


@pytest.mark.asyncio
async def test_session_files_parse_without_metadata(tmp_path):
    """Cubre el fallback a kind='fact' y timestamp=now sin metadata (líneas 26-27)."""
    from app.core.harness.memory.backends.session_files import (
        SessionFilesStore,
        _parse_memory_file,
    )

    store = SessionFilesStore(base_dir=tmp_path)
    (tmp_path / "sin_metadata.md").write_text(
        "# sin_metadata\n\nvalor sin pie de metadata", encoding="utf-8"
    )

    entries = await store.get_all()
    assert len(entries) == 1
    assert entries[0].key == "sin_metadata"
    assert entries[0].kind == "fact"
    assert abs((datetime.now() - entries[0].timestamp).total_seconds()) < 10

    # La función directa también devuelve un timestamp reciente
    entry = _parse_memory_file("# clave\n\nvalor")
    assert entry is not None
    assert entry.kind == "fact"


@pytest.mark.asyncio
async def test_session_files_save_empty_key(tmp_path):
    """Cubre el ValueError cuando la key sanitizada queda vacía (línea 43)."""
    from app.core.harness.memory.backends.session_files import SessionFilesStore

    store = SessionFilesStore(base_dir=tmp_path)
    with pytest.raises(ValueError, match="Key inválida"):
        await store.save(MemoryEntry(key="", value="valor", timestamp=datetime.now()))


@pytest.fixture
def mock_vector_model(monkeypatch):
    """Modelo de embeddings falso: evita descargar fastembed en estos tests."""
    from app.core.harness.memory.backends import vector as vector_module

    fake_model = MagicMock()
    embedding = MagicMock()
    embedding.tolist.return_value = [0.1] * 384
    fake_model.embed.return_value = [embedding]
    monkeypatch.setattr(vector_module.VectorStore, "_model", fake_model)
    return fake_model


def test_create_memory_store_vector_without_local_env(tmp_path, monkeypatch,
                                                      mock_vector_model):
    """El factory cubre el backend vectorial aunque CI use sqlite por defecto."""
    from app.core.config import settings
    from app.core.harness.memory.factory import create_memory_store
    from app.core.harness.memory.backends.vector import VectorStore

    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    store = create_memory_store("vector")

    assert isinstance(store, VectorStore)
    assert store.db_path == tmp_path / "vector.db"


def test_vector_store_empty_preamble(tmp_path, mock_vector_model):
    """Una BD vectorial vacía no inyecta memoria al system prompt."""
    from app.core.harness.memory.backends.vector import VectorStore

    store = VectorStore(db_path=tmp_path / "vec_empty_preamble.db")

    assert store.preamble() == ""


@pytest.mark.asyncio
async def test_vector_store_empty_text_embedding(tmp_path, mock_vector_model):
    """Cubre el vector cero para textos vacíos (línea 57)."""
    from app.core.harness.memory.backends.vector import VectorStore

    store = VectorStore(db_path=tmp_path / "vec_empty.db")

    assert store._embed("") == [0.0] * 384
    assert store._embed("   ") == [0.0] * 384
    mock_vector_model.embed.assert_not_called()


@pytest.mark.asyncio
async def test_vector_store_save_without_inserted_row(tmp_path, mock_vector_model):
    """Cubre el RuntimeError si INSERT ... RETURNING no devuelve fila (línea 78)."""
    from app.core.harness.memory.backends.vector import VectorStore

    store = VectorStore(db_path=tmp_path / "vec_no_row.db")

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = None
    store.conn = mock_conn

    with pytest.raises(RuntimeError, match="No se pudo guardar/actualizar"):
        await store.save(MemoryEntry(key="k", value="v", timestamp=datetime.now()))


@pytest.mark.asyncio
async def test_session_files_invalid_timestamp_uses_now(tmp_path):
    """Un timestamp corrupto en el archivo se sustituye por la fecha actual."""
    from app.core.harness.memory.backends.session_files import SessionFilesStore

    (tmp_path / "recuerdo.md").write_text(
        "# recuerdo\n\nvalor\n\n_[fact] fecha-no-valida_", encoding="utf-8")
    store = SessionFilesStore(base_dir=tmp_path)

    entries = await store.get_all()

    assert len(entries) == 1
    assert entries[0].value == "valor"
    assert abs((datetime.now() - entries[0].timestamp).total_seconds()) < 10


def test_session_files_parse_unexpected_input():
    """Un contenido inesperado no rompe el parser de memoria."""
    from app.core.harness.memory.backends.session_files import _parse_memory_file

    assert _parse_memory_file(None) is None


@pytest.mark.asyncio
async def test_session_files_skips_unreadable_entries(tmp_path):
    """Un archivo .md ilegible se omite en recall y get_all."""
    from app.core.harness.memory.backends.session_files import SessionFilesStore

    (tmp_path / "roto.md").mkdir()  # read_text() lanza IsADirectoryError
    (tmp_path / "bueno.md").write_text(
        "# bueno\n\nvalor buscado", encoding="utf-8")
    store = SessionFilesStore(base_dir=tmp_path)

    assert [entry.key for entry in await store.recall("buscado")] == ["bueno"]
    assert [entry.key for entry in await store.get_all()] == ["bueno"]


def _vector_with_axis(axis: int) -> list[float]:
    vector = [0.0] * 384
    vector[axis] = 1.0
    return vector


@pytest.mark.asyncio
async def test_vector_recall_filters_by_distance_threshold(
        tmp_path, mock_vector_model, monkeypatch):
    """Solo se devuelven los recuerdos dentro del umbral de distancia."""
    from app.core.harness.memory.backends.vector import VectorStore

    store = VectorStore(db_path=tmp_path / "vec_threshold.db")
    monkeypatch.setattr(
        store, "_embed",
        lambda text: _vector_with_axis(0) if (
            "cerca" in text or "consulta" in text) else _vector_with_axis(1),
    )
    await store.save(MemoryEntry(
        key="cerca", value="dato cerca", timestamp=datetime.now()))
    await store.save(MemoryEntry(
        key="lejos", value="dato lejos", timestamp=datetime.now()))

    results = await store.recall("consulta")

    assert [entry.key for entry in results] == ["cerca"]


@pytest.mark.asyncio
async def test_vector_recall_unrelated_query_returns_empty(
        tmp_path, mock_vector_model, monkeypatch):
    """Una consulta sin ningún vecino cercano no rellena el cupo con ruido."""
    from app.core.harness.memory.backends.vector import VectorStore

    store = VectorStore(db_path=tmp_path / "vec_unrelated.db")
    await store.save(MemoryEntry(
        key="uno", value="dato uno", timestamp=datetime.now()))

    monkeypatch.setattr(store, "_embed", lambda text: _vector_with_axis(1))

    assert await store.recall("consulta ajena") == []


@pytest.mark.asyncio
async def test_vector_recall_blank_or_zero_limit_returns_empty(
        tmp_path, mock_vector_model, monkeypatch):
    """Consulta vacía y `limit<=0` no llegan a calcular embeddings."""
    from app.core.harness.memory.backends.vector import VectorStore

    store = VectorStore(db_path=tmp_path / "vec_blank.db")
    embed = MagicMock(return_value=_vector_with_axis(0))
    monkeypatch.setattr(store, "_embed", embed)

    assert await store.recall("   ") == []
    assert await store.recall("consulta", limit=0) == []
    assert await store.recall("consulta", limit=-1) == []
    embed.assert_not_called()
