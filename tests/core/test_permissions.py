import json
from unittest.mock import AsyncMock, MagicMock, patch, mock_open

import pytest
from app.core.harness.permissions import PermissionGate, Decision


@pytest.fixture(autouse=True)
def isolated_permissions_file(tmp_path, monkeypatch):
    """Aísla el permissions.json real: cada test usa un .harness temporal."""
    monkeypatch.chdir(tmp_path)


def test_permission_gate_reload_persisted(tmp_path):
    gate = PermissionGate()
    gate.session_allowed.add("old:permiso")
    (tmp_path / ".harness" / "permissions.json").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".harness" / "permissions.json").write_text(
        json.dumps({"session_allowed": ["bash:ls"]}), encoding="utf-8"
    )

    gate.reload_persisted()

    assert gate.session_allowed == {"bash:ls"}


def test_permission_gate_child_shares_state_and_copies_policies(tmp_path):
    gate = PermissionGate(
        ask_user=MagicMock(), persist_file=tmp_path / "permissions.json")
    gate.session_allowed.add("bash:ls")
    gate.policies["bash"] = Decision.ASK

    child = gate.child(allow=["read_file"])

    assert child.session_allowed is gate.session_allowed
    assert child.ask_user is gate.ask_user
    assert child.persist_file == gate.persist_file
    assert child.policies["read_file"] == Decision.ALLOW
    assert child.policies["bash"] == Decision.ASK

    child.session_allowed.add("bash:pwd")
    assert "bash:pwd" in gate.session_allowed
    child.policies["bash"] = Decision.DENY
    assert gate.policies["bash"] == Decision.ASK

    plain_child = gate.child()
    assert plain_child.policies == gate.policies
    assert plain_child.session_allowed is gate.session_allowed


@pytest.mark.asyncio
async def test_permission_gate_allow():
    gate = PermissionGate()
    gate.policies = {"safe_tool": Decision.ALLOW}
    decision = await gate.check("safe_tool", {})
    assert decision == Decision.ALLOW


@pytest.mark.asyncio
async def test_permission_gate_deny():
    gate = PermissionGate()
    gate.policies = {"bad_tool": Decision.DENY}
    decision = await gate.check("bad_tool", {})
    assert decision == Decision.DENY


@pytest.mark.asyncio
async def test_permission_gate_ask_deny_no_ui():
    gate = PermissionGate()
    gate.policies = {"danger_tool": Decision.ASK}
    decision = await gate.check("danger_tool", {})
    assert decision == Decision.DENY


@pytest.mark.asyncio
async def test_permission_gate_ask_user_yes():
    async def mock_ask_user(tool, signature, args, diff_text):
        return "y"

    gate = PermissionGate(ask_user=mock_ask_user)
    gate.policies = {"danger_tool": Decision.ASK}
    decision = await gate.check("danger_tool", {})
    assert decision == Decision.ALLOW


@pytest.mark.asyncio
async def test_permission_gate_ask_user_always():
    async def mock_ask_user(tool, signature, args, diff_text):
        return "a"

    gate = PermissionGate(ask_user=mock_ask_user)
    gate.policies = {"danger_tool": Decision.ASK}

    decision1 = await gate.check("danger_tool", {})
    assert decision1 == Decision.ALLOW

    decision2 = await gate.check("danger_tool", {})
    assert decision2 == Decision.ALLOW
    assert "danger_tool" in gate.session_allowed


@pytest.mark.asyncio
@pytest.mark.parametrize("approved,approved_args,other,other_args", [
    ("bash:grep *.log", {"command": "grep *.log"},
     "bash:grep secrets.log", {"command": "grep secrets.log"}),
    ("bash:grep ?.log", {"command": "grep ?.log"},
     "bash:grep 1.log", {"command": "grep 1.log"}),
    ("bash:cat [ab].txt", {"command": "cat [ab].txt"},
     "bash:cat a.txt", {"command": "cat a.txt"}),
    ("bash:grep *.log", {"command": "grep *.log"},
     "bash:grep .env", {"command": "grep .env"}),
])
async def test_permission_gate_approved_signature_is_literal(
        approved, approved_args, other, other_args):
    """P0.3: los metacaracteres de una firma aprobada no son comodines."""
    ask_user = AsyncMock(return_value="n")
    gate = PermissionGate(ask_user=ask_user)
    gate.session_allowed.add(approved)

    assert await gate.check("bash", approved_args) == Decision.ALLOW
    assert await gate.check("bash", other_args) == Decision.DENY
    ask_user.assert_awaited_once()
    assert ask_user.await_args.args[1] == other
    assert gate.session_allowed == {approved}


@pytest.mark.asyncio
async def test_permission_gate_persisted_approval_is_literal(tmp_path):
    """P0.3: tras reiniciar y recargar permissions.json la firma sigue siendo literal."""
    persist_file = tmp_path / "permissions.json"
    persist_file.write_text(
        json.dumps({"session_allowed": ["bash:grep *.log"]}), encoding="utf-8")
    ask_user = AsyncMock(return_value="n")
    gate = PermissionGate(ask_user=ask_user, persist_file=persist_file)

    assert await gate.check("bash", {"command": "grep *.log"}) == Decision.ALLOW
    assert await gate.check("bash", {"command": "grep secrets.log"}) == Decision.DENY
    assert await gate.check("bash", {"command": "grep .env"}) == Decision.DENY
    assert ask_user.await_count == 2


@pytest.mark.asyncio
async def test_permission_gate_ask_user_no():
    async def mock_ask_user(tool, signature, args, diff_text):  # 🔥 Añadido diff_text
        return "n"

    gate = PermissionGate(ask_user=mock_ask_user)
    gate.policies = {"danger_tool": Decision.ASK}
    decision = await gate.check("danger_tool", {})
    assert decision == Decision.DENY


def test_permission_gate_generate_diff_write():
    gate = PermissionGate()
    args = {"path": "new_file.txt", "content": "Hello\nWorld"}
    diff = gate._generate_diff(args)
    assert diff is not None
    assert "+Hello" in diff
    assert "+World" in diff


def test_permission_gate_generate_diff_edit(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_text("Old content")

    gate = PermissionGate()
    args = {"path": str(test_file), "edits": [
        {"oldText": "Old", "newText": "New"}]}
    diff = gate._generate_diff(args)
    assert diff is not None
    assert "-Old content" in diff
    assert "+New content" in diff


def test_permission_gate_load_error(tmp_path):
    perm_file = tmp_path / "corrupt.json"
    perm_file.write_text("INVALID JSON")
    gate = PermissionGate(persist_file=perm_file)
    assert len(gate.session_allowed) == 0


def test_permission_gate_save_error(tmp_path):
    gate = PermissionGate(persist_file=tmp_path / "subdir" / "file.json")
    gate._save_persisted_permissions()
    assert gate.persist_file.exists()
    assert json.loads(gate.persist_file.read_text(encoding="utf-8")) == {
        "session_allowed": []
    }


def test_permission_gate_signature():
    gate = PermissionGate()
    assert gate._get_signature("bash", {"command": "ls -la"}) == "bash:ls -la"
    assert gate._get_signature(
        "write_file", {"path": "test.txt"}) == "write_file:test.txt"
    assert gate._get_signature("custom_tool", {}) == "custom_tool"


def test_permission_gate_diff_no_file():
    gate = PermissionGate()
    args = {"path": "non_existent.txt", "edits": [
        {"oldText": "a", "newText": "b"}]}
    diff = gate._generate_diff(args)
    assert "does not exist" in diff


def test_permission_gate_diff_edit_not_found(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_text("Content")
    gate = PermissionGate()
    args = {"path": str(test_file), "edits": [
        {"oldText": "NotFound", "newText": "New"}]}
    diff = gate._generate_diff(args)
    assert "not found" in diff


def test_permission_gate_diff_edit_ambiguous(tmp_path):
    """El diff rechaza un `oldText` repetido igual que `EditFileTool`."""
    test_file = tmp_path / "test.txt"
    test_file.write_text("dup\ndup\n")
    gate = PermissionGate()
    args = {"path": str(test_file), "edits": [
        {"oldText": "dup", "newText": "único"}]}
    diff = gate._generate_diff(args)
    assert "ambiguous" in diff


@pytest.mark.asyncio
async def test_permission_gate_ask_denied_final():
    async def mock_ask_user(tool, signature, args, diff_text):
        return "invalid_response"

    gate = PermissionGate(ask_user=mock_ask_user)
    gate.policies = {"tool": Decision.ASK}
    decision = await gate.check("tool", {})
    assert decision == Decision.DENY


# 🔥 NUEVO: Cubre los excepts de lectura (líneas 76-78 y 95-96)
def test_permissions_edge_cases(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_text("Hello")
    gate = PermissionGate()

    # Simulamos error de lectura
    with patch("pathlib.Path.read_text", side_effect=Exception("Read error")):
        diff = gate._generate_diff({"path": str(test_file), "edits": [
                                   {"oldText": "a", "newText": "b"}]})
        assert "Could not read file" in diff


def test_permissions_forced_edge_lines(tmp_path):
    """Fuerza las líneas 45-46 y 76-78 de permissions.py."""
    from app.core.harness.permissions import PermissionGate

    # 1. Forzar 45-46: error al cargar el archivo
    corrupt_file = tmp_path / "corrupt.json"
    corrupt_file.write_text("INVALID JSON")
    gate = PermissionGate(persist_file=corrupt_file)
    assert len(gate.session_allowed) == 0

    # 2. Forzar 76-78: error al leer el archivo para el diff
    test_file = tmp_path / "test.txt"
    test_file.write_text("Hello")

    gate2 = PermissionGate()
    with patch("pathlib.Path.read_text", side_effect=Exception("Read error")):
        diff = gate2._generate_diff({"path": str(test_file), "edits": [
                                    {"oldText": "a", "newText": "b"}]})
        assert "Could not read file" in diff


def test_permissions_forced_lines(tmp_path):
    """Fuerza las líneas 45-46 y 76-78 de permissions.py."""
    from app.core.harness.permissions import PermissionGate

    # 1. Forzar 45-46: error al cargar el archivo
    corrupt_file = tmp_path / "corrupt.json"
    corrupt_file.write_text("INVALID JSON")

    # Mockeamos open para que json.load lance una excepción
    with patch("builtins.open", mock_open(read_data="INVALID JSON")):
        with patch("json.load", side_effect=Exception("JSON Error")):
            gate = PermissionGate(persist_file=corrupt_file)
            # El except se ejecuta y hace pass
            assert len(gate.session_allowed) == 0

    # 2. Forzar 76-78: error al leer el archivo para el diff
    test_file = tmp_path / "test.txt"
    test_file.write_text("Hello")

    gate2 = PermissionGate()
    with patch("pathlib.Path.read_text", side_effect=Exception("Read error")):
        diff = gate2._generate_diff({"path": str(test_file), "edits": [
                                    {"oldText": "a", "newText": "b"}]})
        assert "Could not read file" in diff


def test_permissions_load_loop_45_46(tmp_path):
    """Fuerza la ejecución del for en _load_persisted_permissions."""
    from app.core.harness.permissions import PermissionGate
    import json

    # Creamos un archivo válido con un patrón guardado
    perm_file = tmp_path / "valid_perms.json"
    perm_file.write_text(json.dumps({"session_allowed": ["bash:ls -la"]}))

    # Al instanciar el Gate, debe cargar el permiso y ejecutar el for
    gate = PermissionGate(persist_file=perm_file)

    assert "bash:ls -la" in gate.session_allowed


def test_permissions_generate_diff_error_76_78(tmp_path):
    """Fuerza el except de _generate_diff para write_file."""
    from app.core.harness.permissions import PermissionGate
    from unittest.mock import patch

    # Creamos un archivo real para que entre en el if path.exists()
    real_file = tmp_path / "real.txt"
    real_file.write_text("Original Content")

    gate = PermissionGate()

    # Simulamos un error al leer el archivo
    with patch("pathlib.Path.read_text", side_effect=Exception("Read error")):
        diff = gate._generate_diff({
            "path": str(real_file),
            "content": "New content"
        })

    # Como falló la lectura, old_content es "", y el diff se genera desde vacío
    assert "New content" in diff


def test_permission_gate_diff_edit_empty_old_text(tmp_path):
    """Cubre el aviso cuando un edit tiene 'oldText' vacío (línea 108)."""
    test_file = tmp_path / "test.txt"
    test_file.write_text("Contenido original")

    gate = PermissionGate()
    diff = gate._generate_diff({
        "path": str(test_file),
        "edits": [{"oldText": "", "newText": "Nuevo"}],
    })

    assert diff == "⚠️ edit con 'oldText' vacío: no se puede generar el diff."


def test_save_persisted_permissions_tolerates_unwritable_path(tmp_path):
    """Si no se puede escribir el JSON de permisos, la app sigue funcionando."""
    blocked = tmp_path / "permissions.json"
    blocked.mkdir()
    gate = PermissionGate(ask_user=None, persist_file=blocked)
    gate.session_allowed.add("bash:ls")

    gate._save_persisted_permissions()

    assert list(blocked.iterdir()) == []
