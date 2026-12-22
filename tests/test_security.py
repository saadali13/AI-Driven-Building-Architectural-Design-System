"""store/security.py: no file outside output/ (or private working file) is ever served; brute-force limits work."""
import os

from store import security as sec


def _tree(tmp_path):
    out = tmp_path / "output"
    d = out / "web_generated" / "p1"
    d.mkdir(parents=True)
    (d / "p1_ground_floor_plan_2d.png").write_bytes(b"png")
    (d / "p1_scene3d.json").write_text("{}")
    (d / "layout_geometry.json").write_text("{}")
    (d / "design.archi").write_text("x")
    (tmp_path / ".env").write_text("SECRET=1")
    (out / ".hidden.png").write_bytes(b"x")
    return str(out)


def test_serves_drawings_and_scene(tmp_path):
    out = _tree(tmp_path)
    assert sec.safe_output_path(out, "web_generated/p1/p1_ground_floor_plan_2d.png")
    assert sec.safe_output_path(out, "web_generated/p1/p1_scene3d.json")


def test_blocks_traversal_private_and_hidden(tmp_path):
    out = _tree(tmp_path)
    for bad in ("../.env", "..\\.env", "web_generated/../../.env", "/../.env", "web_generated/p1/layout_geometry.json",
                "web_generated/p1/design.archi", ".hidden.png", "web_generated/p1/x.png\x00.png", "", "web_generated"):
        assert sec.safe_output_path(out, bad) is None, bad


def test_symlink_out_of_tree_is_blocked(tmp_path):
    out = _tree(tmp_path)
    try:
        os.symlink(tmp_path / ".env", os.path.join(out, "leak.png"))
    except (OSError, NotImplementedError):
        return
    assert sec.safe_output_path(out, "leak.png") is None


def test_login_limits_per_email_and_reset():
    key = "limit-test@example.com"
    sec.reset("login_email", key)
    for _ in range(sec.LIMITS["login_email"][0]):
        assert sec.blocked("login_email", key) is None
        sec.hit("login_email", key)
    assert sec.blocked("login_email", key)
    assert sec.blocked("login_email", "someone-else@example.com") is None
    sec.reset("login_email", key)
    assert sec.blocked("login_email", key) is None
