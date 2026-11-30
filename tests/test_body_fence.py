"""Exercise durable server epochs without substituting a world or tool."""
from pathlib import Path

import pytest

from mcmcp.body_fence import BodyFence
from mcmcp.server import BodyClaim, CommandGate


def test_restart_invalidates_a_retained_active_token(tmp_path):
    path = tmp_path / "body-epoch.json"
    token = {"epoch": 7, "owner": "retained", "session": "first", "active": True}
    fence = BodyFence(path)
    fence.commit(token)
    restarted = BodyFence(path)
    assert restarted.state["epoch"] == 7
    assert restarted.state["interrupted"] == "mcp_restart"
    with pytest.raises(PermissionError, match="Stale Minecraft body epoch"):
        restarted.validate("minecraft_rotate", token)
    replacement = {**token, "epoch": 8, "session": "replacement"}
    restarted.commit(replacement)
    restarted.validate("minecraft_rotate", replacement)
    with pytest.raises(PermissionError):
        restarted.validate("minecraft_rotate", token)


def test_active_ownership_rejects_unowned_mutation_but_permits_reads(tmp_path):
    fence = BodyFence(tmp_path / "epoch.json")
    token = {"epoch": 1, "owner": "worker", "session": "owned", "active": True}
    fence.commit(token)
    fence.validate("minecraft_observe", None)
    with pytest.raises(PermissionError, match="active lease token"):
        fence.validate("minecraft_rotate", None)
    with pytest.raises(PermissionError, match="Stale Minecraft body epoch"):
        fence.validate("minecraft_rotate", {**token, "session": "other"})
    fence.commit({**token, "active": False})
    with pytest.raises(PermissionError):
        fence.validate("minecraft_rotate", token)


def test_server_allocates_after_retained_epoch(tmp_path: Path) -> None:
    path = tmp_path / "body-epoch.json"
    previous = BodyFence(path)
    previous.commit({"epoch": 50000, "owner": "worker", "session": "old", "active": True})

    restarted = BodyFence(path)
    gate = CommandGate(restarted)
    claim = gate.claim_body("worker", "new", None)
    assert isinstance(claim, BodyClaim)
    assert claim.epoch == 50001
    assert gate.claim_body("worker", "new", None) == claim
    with pytest.raises(PermissionError, match="Stale Minecraft body epoch"):
        gate.claim_body("worker", "old", 50000)
