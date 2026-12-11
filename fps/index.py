"""Per-tenant retrieval (the "R" in RAG).

BM25 keyword search over paragraph-sized chunks. It needs no extra API key and is easy to inspect,
which suits a prototype. Each tenant gets its own index object built only from that tenant's store;
swap in embeddings (e.g. Voyage) behind the same `search()` signature for production.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from .store import TenantStore

_TOKEN = re.compile(r"[a-z0-9][a-z0-9\.\-%$]*")
_STOP = set("the a an and or of to in for on with by at from as is are was were be been this that it its into per".split())


def tokenize(text: str) -> list[str]:
    return [t.strip(".-") for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


@dataclass
class Chunk:
    chunk_id: str
    contract_id: str
    doc_id: str
    text: str


def chunk_doc(doc, max_words: int = 140) -> list[Chunk]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", doc.text) if p.strip()]
    chunks, buf = [], []
    for p in paras:
        buf.append(p)
        if sum(len(b.split()) for b in buf) >= max_words:
            chunks.append("\n\n".join(buf))
            buf = []
    if buf:
        chunks.append("\n\n".join(buf))
    return [Chunk(f"{doc.doc_id}#{i}", doc.contract_id, doc.doc_id, c) for i, c in enumerate(chunks)]


class TenantIndex:
    def __init__(self, store: TenantStore):
        self.tenant_id = store.tenant_id
        self.chunks: list[Chunk] = []
        for c in store.contracts():
            for d in c.docs:
                self.chunks.extend(chunk_doc(d))
        self._bm25 = BM25Okapi([tokenize(c.text) for c in self.chunks]) if self.chunks else None

    def search(self, query: str, k: int = 8, contract_id: str | None = None) -> list[dict]:
        if not self._bm25:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)
        out = []
        for i in ranked:
            ch = self.chunks[i]
            if contract_id and ch.contract_id != contract_id:
                continue
            if scores[i] <= 0:
                break
            out.append({"chunk_id": ch.chunk_id, "contract_id": ch.contract_id, "doc_id": ch.doc_id,
                        "score": round(float(scores[i]), 3), "text": ch.text})
            if len(out) >= k:
                break
        return out


_cache: dict[str, TenantIndex] = {}
_lock = threading.Lock()


def get_index(store: TenantStore) -> TenantIndex:
    with _lock:
        idx = _cache.get(store.tenant_id)
        if idx is None:
            idx = TenantIndex(store)
            _cache[store.tenant_id] = idx
        return idx


def reset_indexes() -> None:
    with _lock:
        _cache.clear()
