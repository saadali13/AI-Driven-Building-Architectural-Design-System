"""Speed fixes (1 Dec): no duplicate listings from repeated clicks, owner can remove a listing, batched list
endpoints return the same data with a fixed number of queries, and the short sign-in cache never outlives a write."""
import contextlib

from tests.test_community import env, U, AD, R, verify_architect  # noqa: F401  (env is a fixture)

LISTING = {"category_id": "architects", "title": "Residential design",
           "description": "Pakistani homes 5 marla to 1 kanal, CDA approvals.", "city": "Islamabad"}


@contextlib.contextmanager
def count_queries():
    from store import db
    orig = db._connect_sqlite
    n = {"q": 0}

    class P:
        def __init__(s, c): s._c = c
        def execute(s, *a, **k):
            n["q"] += 1
            return s._c.execute(*a, **k)
        def __getattr__(s, k): return getattr(s._c, k)

    @contextlib.contextmanager
    def counted():
        with orig() as c:
            yield P(c)
    db._connect_sqlite = counted
    try:
        yield n
    finally:
        db._connect_sqlite = orig


def test_repeated_save_does_not_duplicate_and_remove_works(env):
    e = env
    ids = {U(e, "arch", "POST", "/api/marketplace/listing/save", dict(LISTING))[1]["id"] for _ in range(4)}
    assert len(ids) == 1                                               # four clicks, one listing
    st, mine, _ = U(e, "arch", "GET", "/api/marketplace/my-listings")
    assert st == 200 and len(mine["items"]) == 1
    lid = ids.pop()
    assert U(e, "home", "POST", "/api/marketplace/listing/remove", {"id": lid})[0] == 404   # not the owner
    assert U(e, "arch", "POST", "/api/marketplace/listing/remove", {"id": lid})[0] == 200
    assert U(e, "arch", "GET", "/api/marketplace/my-listings")[1]["items"] == []
    assert U(e, "arch", "POST", "/api/marketplace/listing/save", dict(LISTING, id=lid))[0] == 404  # can't edit a removed one
    st, again, _ = U(e, "arch", "POST", "/api/marketplace/listing/save", dict(LISTING))           # can list it again
    assert st == 200 and again["id"] != lid


def test_list_pages_use_fixed_number_of_queries(env):
    e = env
    verify_architect(e)
    for i in range(6):
        st, l, _ = U(e, "arch", "POST", "/api/marketplace/listing/save", dict(LISTING, title=f"Residential design {i}"))
        assert AD(e, "POST", "marketplace/listing/decide", dict(R, id=l["id"], decision="approve"))[0] == 200
    U(e, "home", "POST", "/api/messages/send", {"listing_id": l["id"], "text": "Can you design my 10 marla?"})
    with count_queries() as n:
        st, mine, _ = U(e, "arch", "GET", "/api/marketplace/my-listings")
    assert st == 200 and len(mine["items"]) == 6 and all(i["verified"] for i in mine["items"])
    assert n["q"] <= 8, n                                              # was 3 per listing + 2
    with count_queries() as n:
        st, pub, _ = U(e, None, "GET", "/api/marketplace/listings")
    assert pub["total"] == 6 and n["q"] <= 8, n
    with count_queries() as n:
        st, conv, _ = U(e, "arch", "GET", "/api/messages/conversations")
    assert conv["unread_total"] == 1 and conv["items"][0]["with"]["name"] == "Hamid Homeowner"
    assert conv["items"][0]["last_message"].startswith("Can you design") and n["q"] <= 8, n
    with count_queries() as n:
        st, users, _ = AD(e, "GET", "users")
    assert st == 200 and users["total"] >= 4 and n["q"] <= 10, n


def test_sign_in_cache_is_cleared_by_writes(env):
    e = env
    from store import accounts
    tok = accounts.login("other@example.com", "longpassword")["token"]
    assert accounts.user_for_token(tok, cached=True)["email"] == "other@example.com"
    accounts.logout(tok)
    # within the cache window a cached GET could still see the session, so every non-GET request clears it
    accounts.clear_user_cache()
    assert accounts.user_for_token(tok, cached=True) is None
    assert accounts.user_for_token(tok) is None                       # uncached path never trusts the cache


def test_homeowner_sees_review_status_of_designs_sent(env):
    """GET /api/shares/sent: what the homeowner sent to a professional, and whether that professional commented."""
    e = env
    from store import projects
    verify_architect(e)
    projects.record_design({"project_id": "snt1", "status": "PASS", "success": True, "brief": "10 marla",
                            "project_title": "My house", "images": {"ground": "/output/snt1/g.png"}},
                           owner_id=e["home"]["id"])
    st, l, _ = U(e, "arch", "POST", "/api/marketplace/listing/save", dict(LISTING))
    assert AD(e, "POST", "marketplace/listing/decide", dict(R, id=l["id"], decision="approve"))[0] == 200
    r = U(e, "home", "POST", "/api/shares/create", {"project_id": "snt1", "listing_id": l["id"],
                                                    "message": "Is this design valid and buildable?"})
    assert r[0] == 200, r
    arch_id = e["arch"]["id"]
    st, body, _ = U(e, "home", "GET", "/api/shares/sent", with_user=arch_id)
    assert st == 200 and len(body["items"]) == 1
    it = body["items"][0]
    assert it["project_id"] == "snt1" and it["with"]["id"] == arch_id and it["comments"]["total"] == 0
    U(e, "arch", "POST", "/api/reviews/comments/add", {"project_id": "snt1", "text": "Stair is too steep", "floor": 0,
                                                       "x_ft": 5, "y_ft": 5})
    it = U(e, "home", "GET", "/api/shares/sent", with_user=arch_id)[1]["items"][0]
    assert it["comments"] == {"open": 1, "resolved": 0, "total": 1} and it["last_comment_at"]
    assert U(e, "home", "GET", "/api/shares/sent", with_user=e["other"]["id"])[1]["items"] == []   # other pros: none
    assert U(e, "other", "GET", "/api/shares/sent")[1]["items"] == []                              # only my own shares
    assert U(e, None, "GET", "/api/shares/sent")[0] == 401
