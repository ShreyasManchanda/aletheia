import logging
import os
from typing import Optional

import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

logger = logging.getLogger(__name__)

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

_reranker_instance: Optional["Reranker"] = None


class Reranker:
    def __init__(self, model_name: str = MODEL_NAME):
        self.model_name = model_name
        self._tokenizer = None
        self._model = None
        self._loaded = False
    
    def load_model(self) -> bool:
        if self._loaded:
            return self._model is not None
        
        try:
            logger.info(f"Loading cross-encoder model: {self.model_name}")
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self._model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
            self._model.eval()
            self._loaded = True
            logger.info("Cross-encoder model loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to load cross-encoder model: {e}")
            self._model = None
            return False
    
    def _predict_scores(self, pairs: list[tuple[str, str]]) -> list[float]:
        if not pairs:
            return []
        
        inputs = self._tokenizer(
            pairs,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )
        
        with torch.no_grad():
            outputs = self._model(**inputs)
            logits = outputs.logits
            scores = logits.squeeze(-1).tolist()
        
        if isinstance(scores, float):
            scores = [scores]
        
        return scores
    
    def rerank(
        self,
        query: str,
        chunks: list[dict],
        top_k: int = 10,
    ) -> list[dict]:
        if not chunks:
            return []
        
        if not query or not query.strip():
            return chunks[:top_k]
        
        if not self._loaded or self._model is None:
            if not self.load_model():
                logger.warning("Reranker not available, returning unranked results")
                return chunks[:top_k]
        
        valid_chunks = [c for c in chunks if c.get("text") and c.get("chunk_id")]
        
        if not valid_chunks:
            return chunks[:top_k]
        
        pairs = [(query, c.get("text", "")) for c in valid_chunks]
        
        try:
            scores = self._predict_scores(pairs)
            
            for i, chunk in enumerate(valid_chunks):
                chunk["rerank_score"] = float(scores[i])
            
            rerank_scores = [c.get("rerank_score", 0) for c in valid_chunks]
            min_score = min(rerank_scores)
            max_score = max(rerank_scores)
            score_range = max_score - min_score if max_score != min_score else 1.0
            
            all_same = max_score == min_score
            hybrid_scores = []
            for chunk in valid_chunks:
                vec_score = chunk.get("hybrid_score", chunk.get("score", 0))
                rerank_score = chunk.get("rerank_score", 0)
                
                if all_same:
                    combined = vec_score
                else:
                    norm_rerank = (rerank_score - min_score) / score_range
                    combined = norm_rerank
                
                hybrid_scores.append(combined)
            
            scored = list(zip(valid_chunks, hybrid_scores))
            scored.sort(key=lambda x: x[1], reverse=True)
            
            results = []
            seen_ids = set()
            for chunk, score in scored:
                chunk_id = chunk.get("chunk_id")
                if chunk_id not in seen_ids:
                    chunk["final_score"] = round(score, 4)
                    results.append(chunk)
                    seen_ids.add(chunk_id)
            
            return results[:top_k]
        
        except Exception as e:
            logger.warning(f"Reranking failed: {e}")
            return valid_chunks[:top_k]


def get_reranker() -> Reranker:
    global _reranker_instance
    if _reranker_instance is None:
        _reranker_instance = Reranker()
    return _reranker_instance


def preload_reranker() -> bool:
    reranker = get_reranker()
    return reranker.load_model()
