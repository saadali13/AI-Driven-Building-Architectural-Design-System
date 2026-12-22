import base64
import os
import time
import pytest

from store import community as C, projects as P, settings
from store.db import connect


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHAI_INSTANCE_DIR", str(tmp_path / "instance"))
    if not os.environ.get("ARCHAI_TEST_PG_MODE"):
        monkeypatch.delenv("DATABASE_URL", raising=False)
    settings.invalidate()
    yield


PNG_1X1 = base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
).decode("ascii")


def _make_user(email: str, name: str, role: str) -> dict:
    with connect() as con:
        con.execute(
            "INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
            (email, name, role, "hash", time.time()),
        )
        r = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        return dict(r)


def _make_live_listing(owner: dict, category_id: str = "contractor") -> str:
    lid = C._id("ls")
    with connect() as con:
        C._ensure_categories(con)
        con.execute(
            "INSERT INTO mk_listings (id, owner_id, category_id, title, city, description, status, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,'live',?,?)",
            (lid, owner["id"], category_id, "Test Builder", "Lahore", "Grey structure & turnkey", time.time(), time.time()),
        )
    return lid


def test_message_image_magic_bytes_and_signed_url_access(tmp_path, monkeypatch):
    ho = _make_user("ho1@example.com", "Homeowner One", "customer")
    pro = _make_user("pro1@example.com", "Contractor One", "contractor")
    intruder = _make_user("other1@example.com", "Intruder", "customer")
    lid = _make_live_listing(pro)

    # Spoofed magic bytes rejected with 422
    st, body, _ = C.handle_user(
        "POST",
        "/api/messages/send",
        {},
        {
            "listing_id": lid,
            "text": "See site photo",
            "attachments": [
                {"kind": "image", "mime": "image/jpeg", "data_base64": base64.b64encode(b"not-a-jpg").decode("ascii")}
            ],
        },
        ho,
    )
    assert st == 422

    # Corrupt image after valid PNG magic bytes rejected with 422 (never stored raw)
    corrupt_png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"corrupt-payload").decode("ascii")
    st_corrupt, body_corrupt, _ = C.handle_user(
        "POST",
        "/api/messages/send",
        {},
        {
            "listing_id": lid,
            "text": "Corrupt photo",
            "attachments": [{"kind": "image", "mime": "image/png", "data_base64": corrupt_png}],
        },
        ho,
    )
    assert st_corrupt == 422
    assert "could not be processed" in body_corrupt["error"].lower()

    # Valid PNG accepted
    st, body, _ = C.handle_user(
        "POST",
        "/api/messages/send",
        {},
        {
            "listing_id": lid,
            "text": "Here is the plot photo",
            "attachments": [{"kind": "image", "mime": "image/png", "data_base64": PNG_1X1, "name": "plot.png"}],
        },
        ho,
    )
    assert st == 200, (st, body, pid)
    cid = body["conversation_id"]
    att = body["attachments"][0]
    assert att["kind"] == "image"
    assert "/api/messages/attachment/file?" in att["url"]

    # Before pro opens thread, seen is False
    st_ho, th_ho, _ = C.handle_user("GET", "/api/messages/thread", {"conversation_id": cid}, {}, ho)
    assert st_ho == 200
    assert th_ho["messages"][0]["seen"] is False

    # Pro opens thread -> marks read; ho now sees seen=True
    st_pro, th_pro, _ = C.handle_user("GET", "/api/messages/thread", {"conversation_id": cid}, {}, pro)
    assert st_pro == 200
    pro_url = th_pro["messages"][0]["attachments"][0]["url"]
    assert len(th_pro["messages"][0]["attachments"]) == 1

    st_ho2, th_ho2, _ = C.handle_user("GET", "/api/messages/thread", {"conversation_id": cid}, {}, ho)
    assert st_ho2 == 200
    assert th_ho2["messages"][0]["seen"] is True

    # Signed URL works for pro, rejected for intruder or tampered sig
    from urllib.parse import parse_qs, urlparse
    qs = {k: v[-1] for k, v in parse_qs(urlparse(pro_url).query).items()}
    st_img, img_bytes, ctype = C.handle_user("GET", "/api/messages/attachment/file", qs, {}, pro)
    assert st_img == 200
    assert isinstance(img_bytes, (bytes, bytearray)) and len(img_bytes) > 0
    assert ctype == "image/png"

    st_bad_user, _, _ = C.handle_user("GET", "/api/messages/attachment/file", qs, {}, intruder)
    assert st_bad_user == 403

    bad_qs = dict(qs, sig="0" * 32)
    st_bad_sig, _, _ = C.handle_user("GET", "/api/messages/attachment/file", bad_qs, {}, pro)
    assert st_bad_sig == 403


def test_message_design_attachment_grants_share_and_review_syncs_to_thread():
    ho = _make_user("ho2@example.com", "Homeowner Two", "customer")
    pro = _make_user("pro2@example.com", "Architect Two", "architect")
    # only verified professionals may open a shared design (store.projects.can_access) - verify this one
    with connect() as c:
        c.execute("INSERT INTO verifications(id, user_id, kind, status, submitted_at, decided_at, created_at, "
                  "updated_at) VALUES(?,?,?,?,?,?,?,?)", ("v-pro2", pro["id"], "architect", "approved",
                                                         time.time(), time.time(), time.time(), time.time()))
    lid = _make_live_listing(pro, "architect")

    P.record_design(
        {
            "project_id": "archi_msg_1",
            "status": "PASS",
            "success": True,
            "brief": "10 marla",
            "project_title": "10 Marla Villa",
            "images": {"g": "x.png"},
        },
        ho["id"],
        None,
        "generate",
        "",
    )
    pid = P.root_for("archi_msg_1")

    # Send message with design attachment
    st, body, _ = C.handle_user(
        "POST",
        "/api/messages/send",
        {},
        {
            "listing_id": lid,
            "text": "Please check this plan",
            "attachments": [{"kind": "design", "project_id": pid}],
        },
        ho,
    )
    assert st == 200, (st, body, pid)
    cid = body["conversation_id"]
    assert body["attachments"][0]["kind"] == "design"
    assert body["attachments"][0]["project_id"] == pid

    # Sent shares shows status='waiting'
    st_sent, sent_body, _ = C.handle_user("GET", "/api/shares/sent", {"with_user": str(pro["id"])}, {}, ho)
    assert st_sent == 200
    assert len(sent_body["items"]) == 1
    assert sent_body["items"][0]["status"] == "waiting"

    # Pro adds a comment on the plan -> appears in comments AND in conversation thread, status becomes 'replied'
    st_rv, rv_body, _ = C.handle_user(
        "POST",
        "/api/reviews/comments/add",
        {},
        {"project_id": pid, "text": "Kitchen needs better ventilation window."},
        pro,
    )
    assert st_rv == 200

    st_th, th_body, _ = C.handle_user("GET", "/api/messages/thread", {"conversation_id": cid}, {}, ho)
    assert st_th == 200
    assert any("Kitchen needs better ventilation window." in m["text"] for m in th_body["messages"])

    st_sent2, sent_body2, _ = C.handle_user("GET", "/api/shares/sent", {"with_user": str(pro["id"])}, {}, ho)
    assert st_sent2 == 200
    assert sent_body2["items"][0]["status"] == "replied"
