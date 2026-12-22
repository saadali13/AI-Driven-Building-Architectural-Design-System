"""Retrieval quality: a question that names a city / scheme / authority gets that authority's rules first
(local LSA + BM25 index, no AI calls). Baseline before the authority boost: precision@5 0.83, top-1 11/12."""
import pytest

from generation.rag.vector_store import authority_hint, hybrid_search

CASES = [
    ("front setback 10 marla house LDA Lahore", "LDA"),
    ("rear setback for 1 kanal plot in CDA Islamabad", "CDA"),
    ("DHA Lahore boundary wall height", "DHA_LAHORE"),
    ("Bahria Town Rawalpindi basement allowed", "BAHRIA_RWP_ISB"),
    ("RDA Rawalpindi ground coverage 5 marla", "RDA"),
    ("DHA Islamabad mumty height limit", "DHA_ISB_RWP"),
    ("Lahore basement setback from boundary", "LDA"),
    ("maximum height of building in Islamabad sector houses", "CDA"),
    ("tah khana LDA rules", "LDA"),
    ("car porch side open space DHA Lahore 10 marla", "DHA_LAHORE"),
    ("number of storeys allowed CDA 500 sq yd", "CDA"),
    ("projection of balcony over setback Rawalpindi", "RDA"),
]


def test_authority_hint_only_when_a_place_is_named():
    assert authority_hint("Lahore basement setback") == "LDA"
    assert authority_hint("DHA Islamabad mumty") == "DHA_ISB_RWP"
    assert authority_hint("minimum stair width") is None
    assert authority_hint("bedroom size for a guest room") is None


def test_rules_of_the_named_authority_come_first():
    try:
        results = [(auth, hybrid_search(q, k=5, collections=["rules", "regulations"])) for q, auth in CASES]
    except FileNotFoundError as e:
        pytest.skip(f"vector index not built: {e}")
    good = sum(sum(str((h.get("meta") or {}).get("authority")) == a for h in hits) for a, hits in results)
    top1 = sum(bool(hits) and str((hits[0].get("meta") or {}).get("authority")) == a for a, hits in results)
    assert good / (5 * len(CASES)) >= 0.9
    assert top1 == len(CASES)


def test_codes_are_not_filtered_by_authority():
    hits = hybrid_search("minimum width of a residential staircase Lahore", k=5, collections=["codes", "guidelines"])
    assert hits, "national codes still answer a question that names a city"
