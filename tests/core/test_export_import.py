import json
import os
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import patch

from app.core.harness.export_import import export_harness, import_harness


def _make_fake_harness_dir(tmp_path: Path) -> Path:
    """Crea un directorio .harness con datos de ejemplo para pruebas."""
    harness_dir = tmp_path / ".harness"
    harness_dir.mkdir()

    # mcp_config.json
    mcp_config = {
        "mcpServers": {
            "git": {"command": "uvx", "args": ["mcp-server-git"]},
            "fetch": {"command": "uvx", "args": ["mcp-server-fetch"]},
        }
    }
    (tmp_path / "mcp_config.json").write_text(json.dumps(mcp_config, indent=2))

    # pricing_config.json
    pricing_config = {
        "providers": {
            "openrouter": {"source": "api", "url": "https://openrouter.ai/api/v1/models"},
            "openai": {"source": "json", "json_file": "pricing.json"},
        }
    }
    (tmp_path / "pricing_config.json").write_text(json.dumps(pricing_config, indent=2))

    # pricing.json
    pricing = {
        "gpt-4o": {"input": 2.5e-6, "output": 1e-5},
        "gpt-4o-mini": {"input": 1.5e-7, "output": 6e-7},
    }
    (tmp_path / "pricing.json").write_text(json.dumps(pricing, indent=2))

    # .env
    (tmp_path / ".env").write_text("LLM_PROVIDER=fake\nOPENROUTER_API_KEY=sk-test\n")

    # .harness/hooks.json
    hooks_config = {
        "hooks": {
            "UserPromptSubmit": [
                {"hooks": [{"type": "command", "command": "python3 .harness/hooks/audit.py"}]}
            ]
        }
    }
    (harness_dir / "hooks.json").write_text(json.dumps(hooks_config, indent=2))

    # .harness/hooks/audit.py
    hooks_dir = harness_dir / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "audit.py").write_text("print('audit')\n")
    (hooks_dir / "no_delete.py").write_text("print('no_delete')\n")

    # .harness/permissions.json
    permissions = {"session_allowed": ["bash:ls"]}
    (harness_dir / "permissions.json").write_text(json.dumps(permissions, indent=2))

    # .harness/pricing_cache.json
    pricing_cache = {"gpt-4o": {"input": 2.5e-6, "output": 1e-5, "cached_at": "2026-01-01"}}
    (harness_dir / "pricing_cache.json").write_text(json.dumps(pricing_cache, indent=2))

    # .harness/sessions/
    sessions_dir = harness_dir / "sessions"
    sessions_dir.mkdir()
    session_data = {
        "session_id": "test_session_1",
        "timestamp": "2026-12-03T10:00:00",
        "message_count": 2,
        "messages": [
            {"role": "user", "content": "hola"},
            {"role": "assistant", "content": "hola mundo"}
        ]
    }
    (sessions_dir / "20261203_100000_test_session_1.json").write_text(json.dumps(session_data, indent=2))

    # .harness/memory.db (base de datos vacía)
    import sqlite3
    db_path = harness_dir / "memory.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TABLE IF NOT EXISTS memories (key TEXT, value TEXT, kind TEXT, timestamp TEXT)")
    conn.commit()
    conn.close()

    # .harness/vector.db (archivo vacío simbólico)
    (harness_dir / "vector.db").touch()

    # .harness/logs/
    logs_dir = harness_dir / "logs"
    logs_dir.mkdir()
    (logs_dir / "2026_12_03_harness.log").write_text("[2026-12-03] Test log entry\n")

    # .harness/token-budget-guard/reports/
    reports_dir = harness_dir / "token-budget-guard" / "reports"
    reports_dir.mkdir(parents=True)
    (reports_dir / "report_20261203.json").write_text(json.dumps({"total_cost": 0.05}, indent=2))

    # .harness/temp_attachments/
    temp_attachments_dir = harness_dir / "temp_attachments"
    temp_attachments_dir.mkdir()
    (temp_attachments_dir / "test_image.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    return tmp_path


class TestExportImport:
    """Tests para exportar e importar la configuración y datos del Harness."""

    def test_export_creates_tar_gz_archive(self, tmp_path):
        """export_harness debe crear un archivo .tar.gz con todo el contenido del directorio."""
        source_dir = _make_fake_harness_dir(tmp_path)
        output_archive = tmp_path / "harness_backup.tar.gz"

        export_harness(source_dir, output_archive)

        assert output_archive.exists(), "El archivo de exportación debe existir"
        assert output_archive.suffix == ".gz", "El archivo debe ser .tar.gz"
        assert output_archive.name.endswith(".tar.gz")

    def test_export_contains_all_expected_files(self, tmp_path):
        """El archivo exportado debe contener todos los archivos esperados del Harness."""
        source_dir = _make_fake_harness_dir(tmp_path)
        output_archive = tmp_path / "harness_backup.tar.gz"

        export_harness(source_dir, output_archive)

        with tarfile.open(output_archive, "r:gz") as tar:
            names = tar.getnames()

        # Verificar archivos clave
        assert any("mcp_config.json" in n for n in names)
        assert any("pricing_config.json" in n for n in names)
        assert any("pricing.json" in n for n in names)
        assert any(".env" in n for n in names)
        assert any("hooks.json" in n for n in names)
        assert any("permissions.json" in n for n in names)
        assert any("pricing_cache.json" in n for n in names)
        assert any("memory.db" in n for n in names)
        assert any("vector.db" in n for n in names)
        assert any("sessions/" in n for n in names)
        assert any("logs/" in n for n in names)
        assert any("hooks/" in n for n in names)
        assert any("token-budget-guard/" in n for n in names)

    def test_import_restores_all_files(self, tmp_path):
        """import_harness debe restaurar todos los archivos en un directorio destino."""
        source_dir = _make_fake_harness_dir(tmp_path)
        output_archive = tmp_path / "harness_backup.tar.gz"
        export_harness(source_dir, output_archive)

        restore_dir = tmp_path / "restored"
        import_harness(output_archive, restore_dir)

        # Verificar archivos clave restaurados
        assert (restore_dir / "mcp_config.json").exists()
        assert (restore_dir / "pricing_config.json").exists()
        assert (restore_dir / "pricing.json").exists()
        assert (restore_dir / ".env").exists()
        assert (restore_dir / ".harness" / "hooks.json").exists()
        assert (restore_dir / ".harness" / "permissions.json").exists()
        assert (restore_dir / ".harness" / "pricing_cache.json").exists()
        assert (restore_dir / ".harness" / "memory.db").exists()
        assert (restore_dir / ".harness" / "vector.db").exists()
        assert (restore_dir / ".harness" / "sessions").exists()
        assert (restore_dir / ".harness" / "logs").exists()
        assert (restore_dir / ".harness" / "hooks").exists()
        assert (restore_dir / ".harness" / "token-budget-guard").exists()

    def test_import_restores_file_contents(self, tmp_path):
        """El contenido de los archivos importados debe coincidir con el original."""
        source_dir = _make_fake_harness_dir(tmp_path)
        output_archive = tmp_path / "harness_backup.tar.gz"
        export_harness(source_dir, output_archive)

        restore_dir = tmp_path / "restored"
        import_harness(output_archive, restore_dir)

        # Verificar contenido de mcp_config.json
        original_mcp = json.loads((source_dir / "mcp_config.json").read_text())
        restored_mcp = json.loads((restore_dir / "mcp_config.json").read_text())
        assert restored_mcp == original_mcp

        # Verificar contenido de permissions.json
        original_perms = json.loads((source_dir / ".harness" / "permissions.json").read_text())
        restored_perms = json.loads((restore_dir / ".harness" / "permissions.json").read_text())
        assert restored_perms == original_perms

        # Verificar contenido de pricing.json
        original_pricing = json.loads((source_dir / "pricing.json").read_text())
        restored_pricing = json.loads((restore_dir / "pricing.json").read_text())
        assert restored_pricing == original_pricing

        # Verificar contenido de sesión
        sessions_dir = restore_dir / ".harness" / "sessions"
        session_files = list(sessions_dir.glob("*.json"))
        assert len(session_files) == 1
        session_data = json.loads(session_files[0].read_text())
        assert session_data["session_id"] == "test_session_1"
        assert session_data["message_count"] == 2