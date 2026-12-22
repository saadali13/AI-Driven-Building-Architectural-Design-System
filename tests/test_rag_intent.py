"""Hybrid RAG (vector + BM25) and the layout-intent step: retrieval, exclusions, validation, solver use."""
import json
import os

import pytest

from generation.rag import vector_store as vs


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    d = tmp_path_factory.mktemp("vec")
    info = vs.build(backend="lsa", out_dir=str(d))
    vs.VectorStore._cache.clear()
    old = vs.INDEX_DIR
    vs.INDEX_DIR = str(d)
    yield info, d
    vs.INDEX_DIR = old
    vs.VectorStore._cache.clear()


def test_index_excludes_synthetic_and_evaluation_data(index):
    info, d = index
    docs, _ = vs.load_corpus()
    pos = json.load(open(os.path.join(d, "doc_positions.json")))
    assert info["excluded"] > 0 and info["count"] == len(pos)
    for i in pos:
        blob = json.dumps(docs[i])
        assert not any(m in blob for m in ("d10_", "d9_qa", "d11_eval", "synthetic_unverified"))


def test_hybrid_search_finds_the_setback_rule(index):
    hits = vs.hybrid_search("10 marla front setback DHA Lahore", k=5, collections=["rules"])
    assert hits and hits[0]["id"].startswith("rules:")
    assert "10 Marla" in hits[0]["text"] and any("vector" in v for v in hits[0]["via"])
    assert all(len(h["via"]) >= 1 for h in hits)


def test_intent_offline_uses_retrieved_reference_layouts(index, monkeypatch):
    monkeypatch.setenv("ARCHAI_LLM_OFF", "1")
    from generation.layout_intent import plan_layout
    it = plan_layout("5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, lounge, car porch", {}, 25, 45, "LDA", 2, 3)
    assert it["valid"] and "offline" in it["source"]
    assert sum(it["bedrooms_per_floor"].values()) == 3
    cards = {p["card_id"] for p in it["context"]["reference_layouts"]}
    assert cards and set(it["reference_layouts_used"]) <= cards
    assert all(c.startswith("pc_5m") for c in list(cards)[:2])          # closest plot size first


def test_llm_intent_is_validated_and_cannot_invent_citations(index):
    from generation.layout_intent import design_context, _validate
    ctx = design_context("10 marla house", 35, 65, "DHA_LAHORE", 2, 4)
    raw = {"storeys": 3, "bedrooms_per_floor": {"0": 2, "1": 2, "5": 9}, "rules_used": ["R9999"] +
           [r["id"] for r in ctx["rules"] if r["citable"]][:1], "reference_layouts_used": ["made_up_plan"],
           "porch_side": "left"}
    it = _validate(raw, ctx, storeys_max=2)
    assert it["valid"] and it["storeys"] == 2
    assert "R9999" not in it["rules_used"] and "made_up_plan" not in it["reference_layouts_used"]
    assert "5" not in it["bedrooms_per_floor"]
    assert _validate({"storeys": "many"}, ctx, 3)["valid"] is False


def test_intent_steers_but_never_overrides_the_brief():
    from generation.program_solver import build_programme
    from generation.layout_intent import apply_intent
    p0 = build_programme("10 marla 35x65, 2 storey, 4 bedrooms", 35, 65, 2)
    p1, pref = apply_intent(p0, {"valid": True, "storeys": 3, "bedrooms_per_floor": {"0": 1, "1": 3},
                                 "porch_side": "right"})
    assert p1.storeys == 2                                   # the client stated 2 storeys
    assert pref == {"porch_side": "right"}
    assert not p1.beds_pinned and p1.beds_total == p0.beds_total   # never changes what the client asked for
