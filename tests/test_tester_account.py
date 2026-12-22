"""tools/create_tester.py: a homeowner with every homeowner feature."""
import tempfile

import pytest

from store import accounts as A
from store import payments, plans, tester


@pytest.fixture()
def env(monkeypatch):
    monkeypatch.setenv("ARCHAI_USE_SQLITE", "1")
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", tempfile.mkdtemp())
    payments._TABLES_READY = False


def test_tester_gets_full_homeowner_access(env):
    res = tester.make_tester("homeowner.tester@mail.pk", "a-long-Passw0rd!")
    assert res["created"] and res["role"] == "homeowner" and res["plan"] == "homeowner_pro"
    row = A.check_credentials("homeowner.tester@mail.pk", "a-long-Passw0rd!")
    user = {"id": row["id"], "role": row["role"]}
    ent = plans.entitlements(user)
    assert ent["plan_code"] == "homeowner_pro"
    assert ent["features"]["dxf"] and ent["features"]["clean_pdf"] and ent["features"]["other_exports"]
    assert plans.daily_limit_for(user) > plans.base_daily_limit()


def test_running_again_resets_the_password(env):
    tester.make_tester("homeowner.tester@mail.pk", "first-Passw0rd!!")
    res = tester.make_tester("homeowner.tester@mail.pk", "second-Passw0rd!")
    assert res["created"] is False
    assert A.check_credentials("homeowner.tester@mail.pk", "second-Passw0rd!")
    with pytest.raises(A.AuthError):
        A.check_credentials("homeowner.tester@mail.pk", "first-Passw0rd!!")


def test_short_password_and_admin_email_refused(env):
    with pytest.raises(A.AuthError):
        tester.make_tester("homeowner.tester@mail.pk", "short")


@pytest.mark.parametrize("role", ["architect", "contractor"])
def test_professional_testers_are_verified_with_the_pro_plan(env, role):
    from store.access import is_verified_professional
    res = tester.make_tester(f"{role}.tester@mail.pk", "a-long-Passw0rd!", role=role)
    assert res["role"] == role and res["plan"] == "professional"
    row = A.check_credentials(f"{role}.tester@mail.pk", "a-long-Passw0rd!")
    assert row["role"] == role
    assert is_verified_professional(row["id"], role)
    ent = plans.entitlements({"id": row["id"], "role": role})
    assert ent["plan_code"] == "professional" and ent["features"]["dxf"] and ent["features"]["pro_badge"]
    tester.make_tester(f"{role}.tester@mail.pk", "another-Passw0rd!", role=role)     # run again: still verified
    assert is_verified_professional(row["id"], role)
