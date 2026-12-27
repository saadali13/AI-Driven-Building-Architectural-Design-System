"""
generation/rag/vector_store.py - dense vector index + hybrid (vector + BM25) retrieval for ArchiCraft AI.

Corpus: data/rag_db/docs.jsonl (regulations, codes, rules, guidelines, plan cards, facades).
Never indexed: synthetic few-shot examples (d10_*), d9 QA pairs, d11 evaluation, synthetic_unverified.

Embedding backends (chosen when the index is built, recorded in info.json):
  * "fastembed:BAAI/bge-small-en-v1.5"  - a small local sentence-embedding model (384-d, runs on CPU, no API
    credit). Needs the `fastembed` package and a one-time model download.
  * "lsa-local"                          - fallback that needs nothing but numpy: TF-IDF + truncated SVD
    (latent semantic analysis, 256-d) learned from this corpus.
Retrieval: cosine similarity on the dense vectors, BM25 on the existing inverted index, fused with
Reciprocal Rank Fusion (RRF, k=60). Citations: only rows whose rule status is "verified_quote" may be cited.

Build:  python -m generation.rag.vector_store build [--backend fastembed|lsa]
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOCS_PATH = os.path.join(ROOT, "data", "rag_db", "docs.jsonl")
INDEX_DIR = os.environ.get("ARCHAI_VECTOR_INDEX") or os.path.join(ROOT, "data", "rag_index", "vector")
FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"
RRF_K = 60

_EXCLUDE_MARKERS = ("d9_qa", "d11_eval", "synthetic_unverified", "d10_")
_TOKEN = re.compile(r"[a-z0-9]+")


# ---------------------------------------------------------------------------------------------
# corpus
# ---------------------------------------------------------------------------------------------
def _excluded(d: Dict[str, Any]) -> bool:
    blob = json.dumps(d.get("id", "")) + json.dumps(d.get("meta", {})) + json.dumps(d.get("citation", {}))
    if any(m in blob for m in _EXCLUDE_MARKERS):
        return True
    return "synthetic" in str((d.get("citation") or {}).get("type", "")).lower()


def load_corpus(path: Optional[str] = None) -> Tuple[List[Dict[str, Any]], List[int]]:
    """All docs (same order as the BM25 index) and the positions that may be retrieved."""
    path = path or DOCS_PATH
    docs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    keep = [i for i, d in enumerate(docs) if not _excluded(d)]
    return docs, keep


def _doc_text(d: Dict[str, Any]) -> str:
    cit = d.get("citation") or {}
    head = " ".join(str(x) for x in (d.get("collection"), cit.get("document"), cit.get("section")) if x)
    return (head + " | " + str(d.get("text", "")))[:4000]


def tokenize(text: str) -> List[str]:
    return _TOKEN.findall((text or "").lower())


# ---------------------------------------------------------------------------------------------
# embedders
# ---------------------------------------------------------------------------------------------
class FastEmbedder:
    name = "fastembed:" + FASTEMBED_MODEL

    def __init__(self):
        from fastembed import TextEmbedding          # optional dependency
        self.model = TextEmbedding(FASTEMBED_MODEL)

    def fit(self, texts: List[str]) -> np.ndarray:
        return self.encode(texts)

    def encode(self, texts: List[str]) -> np.ndarray:
        v = np.asarray(list(self.model.embed(texts)), dtype=np.float32)
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)

    def state(self) -> Dict[str, Any]:
        return {}


class LSAEmbedder:
    """TF-IDF + truncated SVD (numpy only). Learned from the corpus itself; deterministic (fixed seed)."""
    name = "lsa-local"

    def __init__(self, dims: int = 256, vocab_size: int = 8000, state: Optional[Dict[str, Any]] = None):
        self.dims, self.vocab_size = dims, vocab_size
        if state:
            self.vocab = {t: i for i, t in enumerate(state["vocab"])}
            self.idf = np.asarray(state["idf"], dtype=np.float32)
            self.proj = np.asarray(state["proj"], dtype=np.float32)

    def _tfidf(self, texts: List[str]) -> np.ndarray:
        X = np.zeros((len(texts), len(self.vocab)), dtype=np.float32)
        for r, t in enumerate(texts):
            for tok in tokenize(t):
                j = self.vocab.get(tok)
                if j is not None:
                    X[r, j] += 1.0
        X = np.log1p(X) * self.idf
        return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)

    def fit(self, texts: List[str]) -> np.ndarray:
        df: Dict[str, int] = {}
        for t in texts:
            for tok in set(tokenize(t)):
                df[tok] = df.get(tok, 0) + 1
        terms = sorted((c, t) for t, c in df.items() if c >= 2 and len(t) > 1)[::-1][: self.vocab_size]
        self.vocab = {t: i for i, (_, t) in enumerate(sorted(terms, key=lambda x: x[1]))}
        n = len(texts)
        self.idf = np.zeros(len(self.vocab), dtype=np.float32)
        for t, j in self.vocab.items():
            self.idf[j] = math.log((1 + n) / (1 + df[t])) + 1.0
        X = self._tfidf(texts)
        # randomized truncated SVD: X ~ U S Vt ; document vectors = X Vt.T
        rng = np.random.default_rng(42)
        k = min(self.dims, min(X.shape) - 1)
        Q, _ = np.linalg.qr(X.T @ (X @ rng.standard_normal((X.shape[1], k + 10)).astype(np.float32)))
        B = X @ Q
        _, _, vt = np.linalg.svd(B, full_matrices=False)
        self.proj = (Q @ vt.T[:, :k]).astype(np.float32)          # vocab -> k
        return self.encode(texts)

    def encode(self, texts: List[str]) -> np.ndarray:
        v = self._tfidf(texts) @ self.proj
        return (v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)).astype(np.float32)

    def state(self) -> Dict[str, Any]:
        inv = sorted(self.vocab, key=self.vocab.get)
        return {"vocab": inv, "idf": self.idf.tolist(), "proj": self.proj.tolist()}


def make_embedder(backend: str = "auto"):
    if backend in ("auto", "fastembed"):
        try:
            return FastEmbedder()
        except Exception as e:
            if backend == "fastembed":
                raise
            print(f"[vector_store] fastembed not available ({str(e)[:80]}); using the local LSA embedder")
    return LSAEmbedder()


# ---------------------------------------------------------------------------------------------
# build / load
# ---------------------------------------------------------------------------------------------
def build(backend: str = "auto", out_dir: Optional[str] = None) -> Dict[str, Any]:
    out_dir = out_dir or INDEX_DIR
    docs, keep = load_corpus()
    emb = make_embedder(backend)
    t0 = time.time()
    vecs = emb.fit([_doc_text(docs[i]) for i in keep])
    os.makedirs(out_dir, exist_ok=True)
    np.save(os.path.join(out_dir, "vectors.npy"), vecs)
    with open(os.path.join(out_dir, "doc_positions.json"), "w") as f:
        json.dump(keep, f)
    st = emb.state()
    if st:
        with open(os.path.join(out_dir, "lsa_state.json"), "w") as f:
            json.dump(st, f)
    info = {"backend": emb.name, "dims": int(vecs.shape[1]), "count": len(keep), "excluded": len(docs) - len(keep),
            "corpus": os.path.relpath(DOCS_PATH, ROOT), "corpus_bytes": os.path.getsize(DOCS_PATH), "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "seconds": round(time.time() - t0, 1),
            "excluded_markers": list(_EXCLUDE_MARKERS) + ["citation type 'synthetic'"]}
    with open(os.path.join(out_dir, "info.json"), "w") as f:
        json.dump(info, f, indent=2)
    return info


class VectorStore:
    _cache: Dict[str, "VectorStore"] = {}

    def __init__(self, index_dir: str = INDEX_DIR):
        self.info = json.load(open(os.path.join(index_dir, "info.json")))
        # the vectors point at line numbers of docs.jsonl: an index made from another version of it would cite the wrong rules
        if self.info.get("corpus_bytes") != os.path.getsize(DOCS_PATH):
            raise ValueError("the vector index was made from another docs.jsonl: run python scripts/build_rag.py")
        self.vecs = np.load(os.path.join(index_dir, "vectors.npy"))
        self.pos = json.load(open(os.path.join(index_dir, "doc_positions.json")))
        self.docs, _ = load_corpus()
        if self.info["backend"] == "lsa-local":
            self.emb = LSAEmbedder(state=json.load(open(os.path.join(index_dir, "lsa_state.json"))))
        else:
            self.emb = FastEmbedder()

    @classmethod
    def get(cls, index_dir: Optional[str] = None) -> "VectorStore":
        index_dir = index_dir or INDEX_DIR
        if index_dir not in cls._cache:
            cls._cache[index_dir] = VectorStore(index_dir)
        return cls._cache[index_dir]

    @classmethod
    def clear_cache(cls) -> None:
        cls._cache.clear()

    def vector_search(self, query: str, k: int = 20, collections: Optional[List[str]] = None) -> List[Tuple[int, float]]:
        q = self.emb.encode([query])[0]
        sims = self.vecs @ q
        order = np.argsort(-sims)
        out = []
        for r in order:
            i = self.pos[int(r)]
            if collections and self.docs[i].get("collection") not in collections:
                continue
            out.append((i, float(sims[r])))
            if len(out) >= k:
                break
        return out


def bm25_search(query: str, k: int = 20, collections: Optional[List[str]] = None,
                allowed: Optional[set] = None) -> List[Tuple[int, float]]:
    from generation.rag.bm25_retriever import _load_rag_database
    docs, post = _load_rag_database()
    scores: Dict[int, float] = {}
    for tok in set(tokenize(query)):
        for i, w in post.get(tok, []):
            scores[i] = scores.get(i, 0.0) + float(w)
    out = []
    for i, s in sorted(scores.items(), key=lambda x: -x[1]):
        if allowed is not None and i not in allowed:
            continue
        if collections and docs[i].get("collection") not in collections:
            continue
        out.append((i, s))
        if len(out) >= k:
            break
    return out


_WARNED = False
_PLACE_WORDS = ("kda", "fda", "faisalabad", "multan", "gujranwala", "lahore", "lda", "islamabad", "cda", "ict", "rawalpindi", "rda", "dha", "bahria", "karachi", "sbca",
                "peshawar", "pda", "quetta", "qda", "sindh", "kpk", "balochistan", "isb", "rwp")


def authority_hint(query: str) -> Optional[str]:
    """The building authority a question is about, only when it names a city, scheme or authority
    ('Lahore basement setback' -> LDA, 'DHA Islamabad mumty' -> DHA_ISB_RWP). None for general questions."""
    t = f" {str(query or '').lower()} "
    if not any(re.search(r"\b" + w + r"\b", t) for w in _PLACE_WORDS):
        return None
    try:
        from generation.rag.hybrid_rag import resolve_authority_and_city
        return resolve_authority_and_city(query)[0]
    except Exception:
        return None


def hybrid_search(query: str, k: int = 8, collections: Optional[List[str]] = None,
                  authority: Optional[str] = None, auto_authority: bool = True) -> List[Dict[str, Any]]:
    """Vector + BM25 fused with Reciprocal Rank Fusion. Each hit says which retriever found it.
    When the question names a city / scheme / authority (or `authority` is given), rules of that authority are
    ranked up and rules of another authority down (codes and guidelines without an authority are unaffected), so
    'Lahore basement setback' returns LDA rules, not DHA Lahore ones."""
    try:
        vs = VectorStore.get()
        docs, allowed = vs.docs, set(vs.pos)
        v_hits = vs.vector_search(query, k=60, collections=collections)
    except (OSError, ValueError, KeyError, ImportError) as exc:
        # no usable vector index: the word search alone still answers
        global _WARNED
        if not _WARNED:
            print(f"[rag] vector index not used: {exc}")
            _WARNED = True
        docs, keep = load_corpus()
        allowed, v_hits = set(keep), []
    b_hits = bm25_search(query, k=60, collections=collections, allowed=allowed)
    fused: Dict[int, Dict[str, Any]] = {}
    for name, hits in (("vector", v_hits), ("bm25", b_hits)):
        for rank, (i, s) in enumerate(hits):
            e = fused.setdefault(i, {"rrf": 0.0, "via": []})
            e["rrf"] += 1.0 / (RRF_K + rank + 1)
            e["via"].append(f"{name}#{rank + 1}")
    auth = authority or (authority_hint(query) if auto_authority else None)
    if auth:
        bonus = 1.0 / (RRF_K + 1)
        for i, e in fused.items():
            a = str((docs[i].get("meta") or {}).get("authority") or "")
            if not a or a == "PEC":
                continue
            if a == auth:
                e["rrf"] += bonus
                e["via"].append(f"authority:{auth}")
            else:
                e["rrf"] -= bonus
    out = []
    for i, e in sorted(fused.items(), key=lambda x: -x[1]["rrf"])[:k]:
        d = docs[i]
        out.append({"id": d["id"], "collection": d.get("collection"), "text": str(d.get("text", ""))[:600],
                    "citation": d.get("citation"), "meta": d.get("meta"), "score": round(e["rrf"], 5),
                    "via": e["via"]})
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        b = "auto"
        if "--backend" in sys.argv:
            b = sys.argv[sys.argv.index("--backend") + 1]
            b = {"lsa": "lsa"}.get(b, b)
        print(json.dumps(build("lsa" if b == "lsa" else b), indent=2))
    else:
        for h in hybrid_search(" ".join(sys.argv[1:]) or "10 marla front setback DHA Lahore"):
            print(h["score"], h["via"], h["id"], h["text"][:120].replace("\n", " "))
