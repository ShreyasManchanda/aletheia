import math
import logging
from collections import Counter
from typing import Optional
import re
import threading

from qdrant_client.http.models import Filter

logger = logging.getLogger(__name__)

# Cache for corpus-wide IDF computation
_corpus_doc_freqs: Optional[dict[str, int]] = None
_corpus_avg_doc_len: Optional[float] = None
_corpus_sample_size: Optional[int] = None
_corpus_idf_lock = threading.Lock()


class BM25Scorer:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
    
    def tokenize(self, text: str) -> list[str]:
        if not text:
            return []
        tokens = re.findall(r"\w+", text.lower())
        return [t for t in tokens if len(t) > 1]
    
    def score(
        self,
        query_tokens: list[str],
        doc_tokens: list[str],
        avg_doc_len: float,
        num_docs: int,
        doc_freqs: dict[str, int],
    ) -> float:
        if not query_tokens or not doc_tokens:
            return 0.0
        
        doc_len = len(doc_tokens)
        if doc_len == 0:
            return 0.0
        
        doc_tf = Counter(doc_tokens)
        
        score = 0.0
        for term in query_tokens:
            if term not in doc_tf:
                continue
            
            tf = doc_tf[term]
            df = doc_freqs.get(term, 1)
            
            idf = math.log((num_docs - df + 0.5) / (df + 0.5) + 1.0)
            
            numerator = tf * (self.k1 + 1)
            denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / max(avg_doc_len, 1.0))
            
            score += idf * numerator / denominator
        
        return score


def compute_doc_freqs(documents: list[str]) -> tuple[dict[str, int], float]:
    doc_freqs: dict[str, int] = {}
    total_len = 0
    num_docs = len(documents)
    
    for doc in documents:
        tokens = re.findall(r"\w+", doc.lower())
        tokens = [t for t in tokens if len(t) > 1]
        total_len += len(tokens)
        seen = set(tokens)
        for term in seen:
            doc_freqs[term] = doc_freqs.get(term, 0) + 1
    
    avg_doc_len = total_len / max(num_docs, 1)
    return doc_freqs, avg_doc_len


def compute_corpus_doc_freqs(qdrant_client, max_docs: int = 1000) -> tuple[dict[str, int], float, int]:
    """Compute document frequencies from a large corpus sample for accurate IDF.
    Returns (doc_freqs, avg_doc_len, corpus_sample_size)."""
    global _corpus_doc_freqs, _corpus_avg_doc_len, _corpus_sample_size
    
    with _corpus_idf_lock:
        if _corpus_doc_freqs is not None and _corpus_avg_doc_len is not None and _corpus_sample_size is not None:
            return _corpus_doc_freqs, _corpus_avg_doc_len, _corpus_sample_size
        
        try:
            results = qdrant_client.client.query_points(
                collection_name="aletheia_chunks",
                query=[0.0] * 384,
                limit=max_docs,
                with_payload=True,
                with_vectors=False,
            )
            
            documents = [p.payload.get("text", "") for p in results.points if p.payload]
            if not documents:
                logger.warning("No documents found for corpus IDF computation")
                return {}, 1.0, 0
            
            doc_freqs, avg_doc_len = compute_doc_freqs(documents)
            _corpus_doc_freqs = doc_freqs
            _corpus_avg_doc_len = avg_doc_len
            _corpus_sample_size = len(documents)
            logger.info(f"Computed corpus IDF from {len(documents)} docs, {len(doc_freqs)} unique terms")
            return doc_freqs, avg_doc_len, len(documents)
        except Exception as e:
            logger.warning(f"Failed to compute corpus IDF: {e}")
            return {}, 1.0, 0


def reciprocal_rank_fusion(
    dense_results: list[dict],
    bm25_results: list[dict],
    k: int = 10,
) -> list[dict]:
    scores: dict[str, float] = {}
    chunk_data: dict[str, dict] = {}
    
    for doc in dense_results:
        chunk_id = doc.get("chunk_id")
        if chunk_id:
            chunk_data[chunk_id] = doc
    
    for doc in bm25_results:
        chunk_id = doc.get("chunk_id")
        if chunk_id and chunk_id not in chunk_data:
            chunk_data[chunk_id] = doc
    
    for rank, doc in enumerate(dense_results):
        chunk_id = doc.get("chunk_id")
        if chunk_id:
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (k + rank + 1)
    
    for rank, doc in enumerate(bm25_results):
        chunk_id = doc.get("chunk_id")
        if chunk_id:
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (k + rank + 1)
    
    sorted_chunks = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    
    result = []
    for chunk_id, score in sorted_chunks:
        if chunk_id in chunk_data:
            doc = dict(chunk_data[chunk_id])
            doc["hybrid_score"] = round(score, 6)
            result.append(doc)
    
    return result


def hybrid_search(
    query: str,
    qdrant_client,
    scope_filter: Filter,
    top_k: int = 10,
    dense_multiplier: int = 3,
) -> list[dict]:
    if not query or not query.strip():
        return []
    
    expanded_k = top_k * dense_multiplier
    
    dense_results = qdrant_client.search(
        query=query,
        top_k=expanded_k,
        scope_filter=scope_filter,
    )
    
    if not dense_results:
        return []
    
    doc_freqs, avg_doc_len, corpus_sample_size = compute_corpus_doc_freqs(qdrant_client)
    
    scorer = BM25Scorer()
    query_tokens = scorer.tokenize(query)
    
    if not query_tokens:
        for i, doc in enumerate(dense_results):
            doc["bm25_score"] = 0.0
        return dense_results[:top_k]
    
    num_docs = corpus_sample_size if corpus_sample_size and corpus_sample_size > 0 else len(dense_results)
    bm25_scored = []
    
    for i, doc in enumerate(dense_results):
        doc_text = doc.get("text", "")
        doc_tokens = scorer.tokenize(doc_text)
        bm25_score = scorer.score(query_tokens, doc_tokens, avg_doc_len, num_docs, doc_freqs)
        doc["bm25_score"] = round(bm25_score, 6)
        bm25_scored.append((doc["chunk_id"], bm25_score, i, doc))
    
    bm25_scored.sort(key=lambda x: x[1], reverse=True)
    bm25_results = [item[3] for item in bm25_scored]
    
    merged_results = reciprocal_rank_fusion(dense_results, bm25_results, k=10)
    
    return merged_results[:top_k]
