"""Two clients with the same brief, or one client asking again, must not get the same house."""
from __future__ import annotations

import pytest

from generation import variety as V
from generation.program_solver import solve

BRIEF = "10 marla house 35x65 double storey 4 bedrooms drawing room lounge kitchen 1 car porch LDA Lahore"


@pytest.fixture(autouse=True)
def _own_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "_dir", lambda: str(tmp_path))


def _design(owner: str):
    kw = dict(storeys=2, authority="LDA", style="Modern")
    first = solve(BRIEF, 35, 65, **kw)
    assert first["success"]
    key = V.brief_key(BRIEF, 35, 65)
    lay = V.choose_new(first, lambda i: solve(BRIEF, 35, 65, **kw, variant_index=i, explore_alternatives=False,
                                              keep_pool=True), owner, key, budget_s=60)
    V.remember(owner, key, lay)
    return lay


def test_same_brief_gives_each_client_another_plan():
    plans = [_design("anna"), _design("anna"), _design("bilal")]
    for i, a in enumerate(plans):
        assert a["success"] and V._unmet(a) == 0
        for b in plans[i + 1:]:
            assert V.twin(a, b) <= V.ALIKE


def test_mirrored_plan_counts_as_the_same_plan():
    lay = solve(BRIEF, 35, 65, storeys=2, authority="LDA", style="Modern")
    assert V.twin(V._turned(lay), lay) == 1.0


def test_memory_holds_no_client_details(tmp_path):
    _design("someone@example.com")
    text = "".join(p.read_text() for p in tmp_path.glob("*.json"))
    assert "example.com" not in text and "double storey" not in text


def test_a_plan_that_misses_the_brief_is_not_taken_for_being_different():
    lay = _design("anna")
    worse = dict(solve(BRIEF, 35, 65, storeys=2, authority="LDA", style="Modern", variant_index=1),
                 requirements_report=[{"asked": "x", "met": False}])
    key = V.brief_key(BRIEF, 35, 65)
    assert V.choose_new(lay, lambda i: dict(worse), "anna", key) is lay
