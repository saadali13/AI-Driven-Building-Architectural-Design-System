"""
Evaluation Benchmark for ArchiCraft AI BM25 Lexical Retrieval Engine.
Contains 30 hand-written queries covering municipal building rules, standards,
costs, climate zones, facades, and room norms with expected target IDs.
Calculates Precision@5 and Mean Reciprocal Rank (MRR).
"""
import sys
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from generation.rag.bm25_retriever import BM25Retriever

BENCHMARK_QUERIES = [
    # 1-10: Municipal Rules & Setbacks
    {"query": "LDA residential building setback 10 Marla front rear side", "expected_keywords": ["2.2.1", "10-Marla", "setback"], "domain": "rules"},
    {"query": "CDA minimum space standards Schedule 2 habitable room width", "expected_keywords": ["Schedule-2", "Habitable", "Room"], "domain": "rules"},
    {"query": "LDA stair minimum clear flight width riser tread headroom", "expected_keywords": ["6.4.1", "riser", "tread"], "domain": "rules"},
    {"query": "DHA Lahore boundary wall height and front setback", "expected_keywords": ["setback", "boundary", "front"], "domain": "rules"},
    {"query": "CDA maximum ground coverage percentage residential plots", "expected_keywords": ["coverage", "Schedule", "plot"], "domain": "rules"},
    {"query": "LDA air well OTS minimum area and dimension", "expected_keywords": ["air-well", "OTS", "5.3.3"], "domain": "rules"},
    {"query": "RDA Rawalpindi residential setbacks party line side clearance", "expected_keywords": ["setback", "rear", "front"], "domain": "rules"},
    {"query": "DHA Islamabad car porch projection in front setback", "expected_keywords": ["porch", "setback", "car"], "domain": "rules"},
    {"query": "LDA plinth height above road level crown", "expected_keywords": ["plinth", "road", "height"], "domain": "rules"},
    {"query": "CDA bathroom water closet minimum area ventilation", "expected_keywords": ["Bathroom", "sft", "toilet"], "domain": "rules"},

    # 11-16: Building Code of Pakistan (BCP-2007) Structural Standards
    {"query": "BCP 2007 residential RCC two way slab maximum clear span limit", "expected_keywords": ["slab", "span", "structural"], "domain": "standards"},
    {"query": "Residential RCC beam maximum clear span without intermediate column", "expected_keywords": ["beam", "span", "column"], "domain": "standards"},
    {"query": "Cantilever balcony sunshade projection unsupported overhang", "expected_keywords": ["cantilever", "projection", "balcony"], "domain": "standards"},
    {"query": "Wet area bathroom vertical stacking plumbing core alignment", "expected_keywords": ["stacking", "bath", "plumbing"], "domain": "standards"},
    {"query": "Stair mumty roof tower headroom clear height standard", "expected_keywords": ["mumty", "stair", "headroom"], "domain": "standards"},
    {"query": "Building Code of Pakistan seismic design dead load live load", "expected_keywords": ["seismic", "dead", "load"], "domain": "standards"},

    # 17-22: Construction Costs & Material Rates
    {"query": "Lahore cement rate 50kg bag price grey structure", "expected_keywords": ["cement", "bag", "pkr"], "domain": "costs"},
    {"query": "Grade 60 steel rebar price metric ton Islamabad Rawalpindi", "expected_keywords": ["steel", "ton", "rebar"], "domain": "costs"},
    {"query": "Standard burnt red clay bricks rate per thousand Lahore", "expected_keywords": ["brick", "unit", "pkr"], "domain": "costs"},
    {"query": "Ravi sand Chenab sand coarse aggregate cubic feet rate", "expected_keywords": ["sand", "cft", "rate"], "domain": "costs"},
    {"query": "Margalla crush coarse aggregate concrete mix rate", "expected_keywords": ["crush", "cft", "aggregate"], "domain": "costs"},
    {"query": "Labour rate per sq ft grey structure residential construction", "expected_keywords": ["labour", "sqft", "grey"], "domain": "costs"},

    # 23-26: Climate & Environmental Norms
    {"query": "Lahore seismic zone hazard rating peak ground acceleration", "expected_keywords": ["2A", "seismic", "hazard"], "domain": "climate"},
    {"query": "Islamabad monsoon rainfall storm water drainage rooftop design", "expected_keywords": ["rainfall", "drainage", "roof"], "domain": "climate"},
    {"query": "Solar orientation south facing glazing sunshades Pakistan", "expected_keywords": ["solar", "orientation", "glazing"], "domain": "climate"},
    {"query": "Exterior thermal insulation brick cavity wall energy efficiency", "expected_keywords": ["insulation", "cavity", "wall"], "domain": "climate"},

    # 27-30: Facades & Empirical Room Norms
    {"query": "Modern contemporary facade exterior finish grooved plaster travertine", "expected_keywords": ["contemporary", "facade", "groove"], "domain": "facades"},
    {"query": "Spanish colonial villa facade arched windows terracotta tile roof", "expected_keywords": ["spanish", "arch", "tile"], "domain": "facades"},
    {"query": "Typical 5 Marla bedroom attached bath wardrobe dimensions", "expected_keywords": ["bedroom", "bath", "wardrobe"], "domain": "room_norms"},
    {"query": "Double car porch width clearance sedan SUV parking dimensions", "expected_keywords": ["porch", "car", "width"], "domain": "room_norms"},
]

def run_benchmark():
    retriever = BM25Retriever()
    total_queries = len(BENCHMARK_QUERIES)
    p_at_5_hits = 0
    reciprocal_ranks = []

    print(f"=================================================================")
    print(f"       BM25 RETRIEVAL BENCHMARK REPORT ({total_queries} QUERIES)         ")
    print(f"=================================================================\n")

    for i, item in enumerate(BENCHMARK_QUERIES, 1):
        q = item["query"]
        expected = item["expected_keywords"]
        results = retriever.search(q, top_k=5)
        
        # Check rank of first hit matching any expected keyword
        hit_rank = 0
        for rank, r in enumerate(results, 1):
            text_corpus = (r.get("text", "") + " " + r.get("title", "") + " " + r.get("clause", "")).lower()
            if any(k.lower() in text_corpus for k in expected):
                hit_rank = rank
                break
        
        if hit_rank > 0:
            p_at_5_hits += 1
            reciprocal_ranks.append(1.0 / hit_rank)
        else:
            reciprocal_ranks.append(0.0)

        status_str = f"HIT (Rank {hit_rank})" if hit_rank > 0 else "MISS"
        print(f"[{i:02d}] {q[:55]:<55} | {item['domain']:<10} | {status_str}")

    precision_at_5 = (p_at_5_hits / total_queries) * 100.0
    mrr = sum(reciprocal_ranks) / total_queries

    print(f"\n-----------------------------------------------------------------")
    print(f"BENCHMARK RESULTS SUMMARY:")
    print(f"  Total Hand-Written Queries Evaluated: {total_queries}")
    print(f"  Queries with Relevant Hit in Top 5  : {p_at_5_hits} / {total_queries}")
    print(f"  Precision @ 5                       : {precision_at_5:.1f}%")
    print(f"  Mean Reciprocal Rank (MRR)          : {mrr:.3f}")
    print(f"-----------------------------------------------------------------")
    return precision_at_5, mrr

if __name__ == "__main__":
    run_benchmark()
