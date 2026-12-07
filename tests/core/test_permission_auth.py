import pytest

from app.core.harness.permissions import (
    Decision,
    PermissionBroker,
    PermissionGate,
    PermissionReply,
    UserRole,
)


def test_user_role_enum():
    assert UserRole.ADMIN.value == "admin"
    assert UserRole.OPERATOR.value == "operator"
    assert UserRole.VIEWER.value == "viewer"


@pytest.mark.asyncio
async def test_gate_audit_records_user_on_allow(tmp_path):
    gate = PermissionGate(persist_file=tmp_path / 'perms.json')
    gate.policies = {"bash": Decision.ALLOW}
    gate.set_current_user("alice", UserRole.ADMIN)

    decision = await gate.check("bash", {"command": "ls"})

    assert decision == Decision.ALLOW
    assert gate.audit_log[-1].user_id == "alice"
    assert gate.audit_log[-1].user_role == UserRole.ADMIN
    assert gate.audit_log[-1].tool_name == "bash"
    assert gate.audit_log[-1].signature == "bash:ls"


@pytest.mark.asyncio
async def test_gate_denies_sensitive_tool_for_viewer(tmp_path):
    gate = PermissionGate(persist_file=tmp_path / 'perms.json')
    gate.policies = {"bash": Decision.ASK, "write_file": Decision.ASK, "read_file": Decision.ASK}
    gate.set_current_user("viewer1", UserRole.VIEWER)

    bash = await gate.check("bash", {"command": "ls"})
    write = await gate.check("write_file", {"path": "/tmp/x", "content": "hi"})
    read = await gate.check("read_file", {"path": "README.md"})

    assert bash == Decision.DENY
    assert write == Decision.DENY
    # read_file no es sensible: sigue la política normal (ASK sin broker/user -> deny aquí)
    assert read == Decision.DENY
    # pero por política/ask, no por rol; confirmamos que el rol fue el registrado
    assert gate.audit_log[-1].user_role == UserRole.VIEWER


@pytest.mark.asyncio
async def test_gate_allows_sensitive_tool_for_operator_and_admin(tmp_path):
    gate = PermissionGate(persist_file=tmp_path / 'perms.json')
    gate.policies = {"bash": Decision.ALLOW}
    gate.set_current_user("op1", UserRole.OPERATOR)
    assert await gate.check("bash", {"command": "ls"}) == Decision.ALLOW

    gate.set_current_user("admin1", UserRole.ADMIN)
    assert await gate.check("bash", {"command": "ls"}) == Decision.ALLOW


@pytest.mark.asyncio
async def test_broker_reply_records_resolved_user(tmp_path):
    broker = PermissionBroker()
    gate = PermissionGate(persist_file=tmp_path / 'perms.json', policies={"bash": Decision.ASK}, broker=broker)

    async def responder(request):
        # simula TUI respondiendo como usuario identificado
        broker.reply(request.request_id, "always", user_id="alice", user_role=UserRole.ADMIN)

    broker.add_listener(responder)
    gate.set_current_user("alice", UserRole.ADMIN)
    decision = await gate.check("bash", {"command": "ls"})

    assert decision == Decision.ALLOW
    # auditoría en broker
    entry = broker.audit_log[-1]
    assert entry.user_id == "alice"
    assert entry.user_role == UserRole.ADMIN
    assert entry.signature == "bash:ls"
    assert entry.decision in (PermissionReply.ALWAYS, "always")


@pytest.mark.asyncio
async def test_broker_reply_reject_records_user(tmp_path):
    broker = PermissionBroker()
    gate = PermissionGate(persist_file=tmp_path / 'perms.json', policies={"bash": Decision.ASK}, broker=broker)

    async def responder(request):
        broker.reply(request.request_id, "reject", user_id="bob", user_role=UserRole.OPERATOR)

    broker.add_listener(responder)
    decision = await gate.check("bash", {"command": "ls"})

    assert decision == Decision.DENY
    assert broker.audit_log[-1].user_id == "bob"
    assert broker.audit_log[-1].user_role == UserRole.OPERATOR
    assert broker.audit_log[-1].decision == PermissionReply.REJECT


def test_clear_current_user_resets_to_local_admin(tmp_path):
    gate = PermissionGate(persist_file=tmp_path / 'perms.json')
    gate.set_current_user("alice", UserRole.VIEWER)
    gate.clear_current_user()
    assert gate.user_id == "local"
    assert gate.user_role == UserRole.ADMIN


@pytest.mark.asyncio
async def test_gate_audit_logs_denied_by_policy(tmp_path, caplog):
    gate = PermissionGate(persist_file=tmp_path / 'perms.json')
    gate.policies = {"bash": Decision.DENY}
    gate.set_current_user("alice", UserRole.ADMIN)
    with caplog.at_level("INFO"):
        decision = await gate.check("bash", {"command": "ls"})
    assert decision == Decision.DENY
    assert any("bash" in r.message and "alice" in r.message for r in caplog.records)
