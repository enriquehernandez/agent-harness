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

    def test_export_contains_only_safe_config_files(self, tmp_path):
        """El export debe incluir solo configuración, nunca secretos ni datos sensibles."""
        source_dir = _make_fake_harness_dir(tmp_path)
        output_archive = tmp_path / "harness_backup.tar.gz"

        export_harness(source_dir, output_archive)

        with tarfile.open(output_archive, "r:gz") as tar:
            names = tar.getnames()

        # Configuración permitida
        assert any("mcp_config.json" in n for n in names)
        assert any("pricing_config.json" in n for n in names)
        assert any("pricing.json" in n for n in names)
        assert any(n.endswith("hooks.json") for n in names)
        assert any(n.endswith("permissions.json") for n in names)
        assert any("hooks/audit.py" in n for n in names)
        assert any("hooks/no_delete.py" in n for n in names)

        # Nunca secretos o datos sensibles
        assert not any(n == ".env" or n.endswith("/.env") for n in names)
        assert not any("memory.db" in n for n in names)
        assert not any("vector.db" in n for n in names)
        assert not any("sessions/" in n for n in names)
        assert not any("logs/" in n for n in names)
        assert not any("pricing_cache.json" in n for n in names)
        assert not any("token-budget-guard/" in n for n in names)
        assert not any("temp_attachments/" in n for n in names)

    def test_import_restores_config_files_only(self, tmp_path):
        """import_harness restaura la configuración exportada (solo config)."""
        source_dir = _make_fake_harness_dir(tmp_path)
        output_archive = tmp_path / "harness_backup.tar.gz"
        export_harness(source_dir, output_archive)

        restore_dir = tmp_path / "restored"
        import_harness(output_archive, restore_dir)

        # Configuración restaurada
        assert (restore_dir / "mcp_config.json").exists()
        assert (restore_dir / "pricing_config.json").exists()
        assert (restore_dir / "pricing.json").exists()
        assert (restore_dir / ".harness" / "hooks.json").exists()
        assert (restore_dir / ".harness" / "permissions.json").exists()
        assert (restore_dir / ".harness" / "hooks" / "audit.py").exists()

        # Nunca secretos/datos sensibles
        assert not (restore_dir / ".env").exists()
        assert not (restore_dir / ".harness" / "memory.db").exists()
        assert not (restore_dir / ".harness" / "vector.db").exists()
        assert not (restore_dir / ".harness" / "sessions").exists()
        assert not (restore_dir / ".harness" / "logs").exists()
        assert not (restore_dir / ".harness" / "pricing_cache.json").exists()
        assert not (restore_dir / ".harness" / "token-budget-guard").exists()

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

        # No debe haber datos sensibles restaurados
        assert not (restore_dir / ".env").exists()
        assert not (restore_dir / ".harness" / "sessions").exists()

    def test_export_raises_if_source_missing(self, tmp_path):
        """export_harness debe fallar con claridad si el directorio fuente no existe."""
        import pytest

        with pytest.raises(FileNotFoundError):
            export_harness(tmp_path / "no_existe", tmp_path / "out.tar.gz")

    def test_import_raises_if_archive_missing(self, tmp_path):
        """import_harness debe fallar si el archivo no existe."""
        import pytest

        with pytest.raises(FileNotFoundError):
            import_harness(tmp_path / "nope.tar.gz", tmp_path / "restore")

    def test_import_raises_if_not_tar(self, tmp_path):
        """import_harness debe rechazar archivos que no son tar."""
        import pytest

        bad = tmp_path / "bad.tar.gz"
        bad.write_text("esto no es un tar")
        with pytest.raises(ValueError):
            import_harness(bad, tmp_path / "restore")

    def test_import_rejects_path_traversal(self, tmp_path):
        """import_harness no debe extraer miembros fuera del directorio destino."""
        import io
        import pytest

        archive = tmp_path / "evil.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo(name="../escape.txt")
            data = b"pwned"
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

        restore_dir = tmp_path / "safe"
        with pytest.raises(ValueError):
            import_harness(archive, restore_dir)
        assert not (tmp_path / "escape.txt").exists()

    def test_export_skips_junk_dirs(self, tmp_path):
        """export_harness no debe incluir directorios basura del proyecto."""
        source_dir = _make_fake_harness_dir(tmp_path)
        (source_dir / ".git").mkdir()
        (source_dir / ".git" / "config").write_text("x")
        (source_dir / "__pycache__").mkdir()
        (source_dir / "__pycache__" / "x.pyc").write_bytes(b"x")
        (source_dir / ".venv").mkdir()
        (source_dir / ".venv" / "pyvenv.cfg").write_text("x")
        output_archive = tmp_path / "harness_backup.tar.gz"

        export_harness(source_dir, output_archive)

        with tarfile.open(output_archive, "r:gz") as tar:
            names = tar.getnames()
        assert not any(n == ".git" or n.startswith(".git/") for n in names)
        assert not any("__pycache__" in n for n in names)
        assert not any(n == ".venv" or n.startswith(".venv/") for n in names)

    def test_import_rejects_absolute_and_backslash_names(self, tmp_path):
        """Nombres absolutos o con backslash se rechazan."""
        import io, pytest

        for name in ("/abs.txt", "\\win.txt", ""):
            safe = name.replace("/", "_").replace("\\", "_") or "empty"
            archive = tmp_path / f"bad_{safe}.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                info = tarfile.TarInfo(name=name)
                data = b"x"
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            with pytest.raises(ValueError):
                import_harness(archive, tmp_path / f"out_{safe}")

    def test_import_rejects_special_files(self, tmp_path):
        """Dispositivos/FIFOs no deben extraerse."""
        import io, pytest

        archive = tmp_path / "special.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo(name="fifo")
            info.type = tarfile.FIFOTYPE
            tar.addfile(info)
        with pytest.raises(ValueError):
            import_harness(archive, tmp_path / "out_special")

    def test_import_rejects_symlink_escape(self, tmp_path):
        """Symlinks que apuntan fuera del destino se rechazan."""
        import pytest

        archive = tmp_path / "sym.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo(name="link")
            info.type = tarfile.SYMTYPE
            info.linkname = "../outside"
            tar.addfile(info)
        with pytest.raises(ValueError):
            import_harness(archive, tmp_path / "out_sym")

    def test_import_rejects_absolute_symlink(self, tmp_path):
        """Symlinks con destino absoluto se rechazan."""
        import pytest

        archive = tmp_path / "absym.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo(name="link")
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            tar.addfile(info)
        with pytest.raises(ValueError):
            import_harness(archive, tmp_path / "out_absym")

    def test_import_allows_safe_symlink(self, tmp_path):
        """Un symlink que apunta dentro del destino es válido."""
        # Crea un tar con un archivo y un symlink relativo seguro.
        archive = tmp_path / "ok.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            data = b"hello"
            info = tarfile.TarInfo(name="dir/file.txt")
            info.size = len(data)
            tar.addfile(info, __import__("io").BytesIO(data))
            link = tarfile.TarInfo(name="dir/link.txt")
            link.type = tarfile.SYMTYPE
            link.linkname = "file.txt"
            tar.addfile(link)
        restore = tmp_path / "restored_ok"
        import_harness(archive, restore)
        assert (restore / "dir" / "file.txt").read_bytes() == b"hello"


    def test_export_without_harness_dir_exports_only_top_level_config(self, tmp_path):
        """Si no existe .harness/, solo exporta config de nivel superior."""
        (tmp_path / "mcp_config.json").write_text('{"mcpServers":{}}')
        (tmp_path / "pricing.json").write_text('{}')
        (tmp_path / ".env").write_text("SECRET=1")
        archive = tmp_path / "out.tar.gz"

        export_harness(tmp_path, archive)

        with tarfile.open(archive, "r:gz") as tar:
            names = tar.getnames()
        assert "mcp_config.json" in names
        assert "pricing.json" in names
        assert ".env" not in names

    def test_export_skips_sensitive_files_inside_hooks_dir(self, tmp_path):
        """Nunca exporta secretos aunque aparezcan dentro de un dir permitido."""
        source = _make_fake_harness_dir(tmp_path)
        hooks = source / ".harness" / "hooks"
        (hooks / "secret.pem").write_text("PRIVATE KEY")
        (hooks / "local.key").write_text("KEY")
        (hooks / ".env.local").write_text("SECRET=1")
        (hooks / "__pycache__").mkdir(exist_ok=True)
        (hooks / "__pycache__" / "x.pyc").write_bytes(b"x")
        archive = tmp_path / "out.tar.gz"

        export_harness(source, archive)

        with tarfile.open(archive, "r:gz") as tar:
            names = tar.getnames()
        assert not any(n.endswith(".pem") for n in names)
        assert not any(n.endswith(".key") for n in names)
        assert not any(".env" in n for n in names)
        assert not any("__pycache__" in n for n in names)
        assert any("hooks/audit.py" in n for n in names)

    def test_export_handles_allowed_harness_dir_as_file(self, tmp_path, monkeypatch):
        """Cubre el caso defensivo donde una entrada permitida es archivo."""
        source = _make_fake_harness_dir(tmp_path)
        # Reemplaza el directorio hooks por un archivo con nombre permitido.
        import shutil
        shutil.rmtree(source / ".harness" / "hooks")
        (source / ".harness" / "hooks").write_text("not a dir")

        monkeypatch.setattr(
            "app.core.harness.export_import._ALLOWED_HARNESS_DIRS", {"hooks"})
        archive = tmp_path / "out.tar.gz"
        export_harness(source, archive)

        with tarfile.open(archive, "r:gz") as tar:
            names = tar.getnames()
        assert any(n.endswith(".harness/hooks") for n in names)

    def test_export_skips_sensitive_top_level_name_defensively(self, tmp_path, monkeypatch):
        """Defensa en profundidad: allowlist + filtro sensible."""
        (tmp_path / ".env").write_text("SECRET=1")
        monkeypatch.setattr(
            "app.core.harness.export_import._ALLOWED_TOP_LEVEL", {".env", "mcp_config.json"})
        (tmp_path / "mcp_config.json").write_text("{}")
        archive = tmp_path / "out.tar.gz"

        export_harness(tmp_path, archive)

        with tarfile.open(archive, "r:gz") as tar:
            names = tar.getnames()
        assert ".env" not in names
        assert "mcp_config.json" in names
