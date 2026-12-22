"""Operator password reset (python -m store.admin set-password): new password works, old one and old sessions don't."""
import pytest


def test_operator_set_password(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path))
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from store import accounts
    accounts.register("owner@example.pk", "OldPassw0rd!", "Owner", "homeowner")
    token = accounts.login("owner@example.pk", "OldPassw0rd!")["token"]
    u = accounts.operator_set_password("  Owner@Example.pk ", "NewPassw0rd!x")
    assert u["email"] == "owner@example.pk"
    assert accounts.user_for_token(token) is None
    with pytest.raises(accounts.AuthError):
        accounts.login("owner@example.pk", "OldPassw0rd!")
    assert accounts.login("owner@example.pk", "NewPassw0rd!x")["token"]
    with pytest.raises(accounts.AuthError):
        accounts.operator_set_password("nobody@example.pk", "Whatever123!")
    with pytest.raises(accounts.AuthError):
        accounts.operator_set_password("owner@example.pk", "short")
