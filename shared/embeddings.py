import os
from typing import Optional

import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel


VECTOR_SIZE = 384

_EMBEDDER: Optional[tuple] = None


def get_embedder() -> tuple:
    global _EMBEDDER
    if _EMBEDDER is None:
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        tokenizer = AutoTokenizer.from_pretrained("BAAI/bge-small-en-v1.5")
        model = AutoModel.from_pretrained("BAAI/bge-small-en-v1.5")
        model.eval()
        _EMBEDDER = (tokenizer, model)
    return _EMBEDDER


def embed_text(text: str) -> list[float]:
    embedder = get_embedder()
    if embedder is None:
        return _mock_embed(text)
    
    tokenizer, model = embedder
    encoded = tokenizer([text], padding=True, truncation=True, return_tensors="pt", max_length=512)
    
    with torch.no_grad():
        outputs = model(**encoded)
    
    attention_mask = encoded["attention_mask"]
    token_embeddings = outputs.last_hidden_state
    mask_expanded = attention_mask.unsqueeze(-1).float()
    sum_embeddings = (token_embeddings * mask_expanded).sum(dim=1)
    sum_mask = mask_expanded.sum(dim=1).clamp(min=1e-9)
    mean_pooled = sum_embeddings / sum_mask
    normalized = F.normalize(mean_pooled, p=2, dim=1)
    
    return normalized[0].tolist()


def embed_batch(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    
    embedder = get_embedder()
    if embedder is None:
        return [_mock_embed(t) for t in texts]
    
    tokenizer, model = embedder
    encoded = tokenizer(texts, padding=True, truncation=True, return_tensors="pt", max_length=512)
    
    with torch.no_grad():
        outputs = model(**encoded)
    
    attention_mask = encoded["attention_mask"]
    token_embeddings = outputs.last_hidden_state
    mask_expanded = attention_mask.unsqueeze(-1).float()
    sum_embeddings = (token_embeddings * mask_expanded).sum(dim=1)
    sum_mask = mask_expanded.sum(dim=1).clamp(min=1e-9)
    mean_pooled = sum_embeddings / sum_mask
    normalized = F.normalize(mean_pooled, p=2, dim=1)
    
    return normalized.tolist()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError("Vectors must have same dimension")
    
    a_tensor = torch.tensor(a)
    b_tensor = torch.tensor(b)
    
    dot = (a_tensor * b_tensor).sum().item()
    norm_a = a_tensor.norm().item()
    norm_b = b_tensor.norm().item()
    
    if norm_a == 0 or norm_b == 0:
        return 0.0
    
    return dot / (norm_a * norm_b)


def _mock_embed(text: str) -> list[float]:
    import hashlib
    hash_bytes = hashlib.sha256(text.encode()).digest()
    vec = []
    for i in range(VECTOR_SIZE):
        val = float(int.from_bytes(hash_bytes[i % 32:(i % 32) + 2], 'little') % 1000) / 1000.0
        vec.append(val)
    return vec
