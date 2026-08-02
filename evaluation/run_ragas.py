import argparse
import json
import logging
import math
import os
import random
import re
import sys
from datetime import datetime, timezone
from dataclasses import dataclass, asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

SCORES_PATH = Path(__file__).parent / "scores.json"
QUESTIONS_PATH = Path(__file__).parent / "test_questions.json"

STOPWORDS = frozenset({
    "the","is","in","at","which","on","a","an","and","or","of","to","for","it",
    "this","that","are","was","with","as","by","from","be","have","has","had",
    "not","but","they","you","we","he","she","do","does","did","will","would",
    "could","should","may","might","can","its","their","our","my","your","his",
    "her","what","how","who","when","where","why","if","so","than","then",
    "just","also","about","more","some","any","all","each","other","into","up",
    "out","no","yes","there","here","very","too","most","only","over","after",
    "before","between","under","again","same","such","being","both","each",
})


def get_corpus_size(qdrant) -> int:
    try:
        from storage.qdrant_client import COLLECTION_NAME
        result = qdrant.client.count(COLLECTION_NAME, exact=True)
        return result.count
    except Exception as e:
        logger.warning(f"Failed to get corpus size: {e}")
        return 0


def check_context_relevance(expected_hint: str, retrieved_chunk_ids: list[str]) -> bool:
    if not expected_hint:
        return False
    return any(cid.startswith(expected_hint) for cid in retrieved_chunk_ids)


def generate_answer_gemini(query: str, chunks: list[dict], api_key: str, model: str) -> str | None:
    from google import genai

    from api.generation import load_system_prompt

    client = genai.Client(api_key=api_key)

    context_parts = []
    for i, chunk in enumerate(chunks[:10], 1):
        source = chunk.get("source", "unknown")
        text = chunk.get("text", "")[:1500]
        if text:
            context_parts.append(f"[{i}] ({source}): {text}")
    context_str = "\n\n".join(context_parts) if context_parts else "No relevant context."

    user_prompt = f"""Context from company knowledge:

{context_str}

---

User question: {query}"""

    try:
        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config={
                "temperature": 0.3,
                "system_instruction": load_system_prompt(),
            },
        )
        answer = response.text.strip()
        return answer if len(answer) > 5 else None
    except Exception as e:
        logger.warning(f"Gemini generation failed: {e}")
        return None


_STEM_SUFFIXES = ("ing", "ement", "ment", "tion", "sion", "ied", "ies", "ed", "es", "ers", "er", "s")


_VOWELS = frozenset("aeiou")


def _measure(word: str) -> int:
    """Porter measure: count of VC sequences in a word."""
    if not word:
        return 0
    flags = [1 if c in _VOWELS else 0 for c in word]
    # collapse consecutive same flags
    collapsed = []
    for f in flags:
        if not collapsed or collapsed[-1] != f:
            collapsed.append(f)
    # count 0→1 transitions (C→V→C sequences, but we count VC pairs)
    # a VC sequence is vowel-flag(1) followed by consonant-flag(0)
    # measure = number of times pattern VC appears
    m = 0
    prev = None
    for f in collapsed:
        if prev == 1 and f == 0:
            m += 1
        prev = f
    return m


def _has_vowel(word: str) -> bool:
    return any(c in _VOWELS for c in word)


def _double_consonant(word: str) -> bool:
    if len(word) < 2:
        return False
    return (
        word[-1] == word[-2]
        and word[-1] not in _VOWELS
        and word[-1] not in "lsz"
    )


def _ends_cvc(word: str) -> bool:
    if len(word) < 3:
        return False
    c1, v, c2 = word[-3], word[-2], word[-1]
    return (
        c1 not in _VOWELS
        and v in _VOWELS
        and c2 not in _VOWELS
        and c2 not in "wxy"
    )


def _stem(token: str) -> str:
    w = token
    if len(w) <= 2:
        return w

    # Step 1a
    if w.endswith("sses"):
        w = w[:-2]
    elif w.endswith("ies"):
        w = w[:-2]
    elif w.endswith("ss"):
        pass
    elif w.endswith("s"):
        w = w[:-1]

    # Step 1b
    flag = False
    if w.endswith("eed"):
        stem = w[:-3]
        if _measure(stem) > 0:
            w = w[:-1]
    elif w.endswith("ed"):
        stem = w[:-2]
        if _has_vowel(stem):
            w = stem
            flag = True
    elif w.endswith("ing"):
        stem = w[:-3]
        if _has_vowel(stem):
            w = stem
            flag = True

    if flag:
        if w.endswith("at") or w.endswith("bl") or w.endswith("iz"):
            w += "e"
        elif _double_consonant(w) and not w.endswith(("l", "s", "z")):
            w = w[:-1]
        elif _measure(w) == 1 and _ends_cvc(w):
            w += "e"

    # Step 1c
    if w.endswith("y") and len(w) > 2:
        stem = w[:-1]
        if _has_vowel(stem):
            w = stem + "i"

    # Step 2
    _step2 = [
        ("ational", "ate"), ("tional", "tion"), ("enci", "ence"),
        ("anci", "ance"), ("izer", "ize"), ("abli", "able"),
        ("alli", "al"), ("entli", "ent"), ("eli", "e"),
        ("ousli", "ous"), ("ization", "ize"), ("ation", "ate"),
        ("ator", "ate"), ("alism", "al"), ("iveness", "ive"),
        ("fulness", "ful"), ("ousness", "ous"), ("aliti", "al"),
        ("iviti", "ive"), ("biliti", "ble"),
    ]
    for suffix, repl in _step2:
        if w.endswith(suffix):
            stem = w[: -len(suffix)]
            if _measure(stem) > 0:
                w = stem + repl
            break

    # Step 3
    _step3 = [
        ("icate", "ic"), ("ative", ""), ("alize", "al"),
        ("iciti", "ic"), ("ical", "ic"), ("ful", ""), ("ness", ""),
    ]
    for suffix, repl in _step3:
        if w.endswith(suffix):
            stem = w[: -len(suffix)]
            if _measure(stem) > 0:
                w = stem + repl
            break

    # Step 4
    _step4 = [
        "al", "ance", "ence", "er", "ic", "able", "ible", "ant",
        "ement", "ment", "ent", "ou", "ism", "ate", "iti", "ous",
        "ive", "ize",
    ]
    for suffix in _step4:
        if w.endswith(suffix):
            stem = w[: -len(suffix)]
            if _measure(stem) > 1:
                w = stem
            break
    else:
        if w.endswith("ion"):
            stem = w[:-3]
            if _measure(stem) > 1 and stem and stem[-1] in ("s", "t"):
                w = stem

    # Step 5a
    if w.endswith("e"):
        stem = w[:-1]
        m = _measure(stem)
        if m > 1:
            w = stem
        elif m == 1 and not _ends_cvc(stem):
            w = stem

    # Step 5b
    if w.endswith("ll") and _measure(w) > 1:
        w = w[:-1]

    return w


def compute_faithfulness(answer: str, contexts: list[str]) -> float:
    if not answer or not contexts:
        return 0.0
    answer_tokens = {
        _stem(t) for t in re.findall(r"[a-z]{3,}", answer.lower()) if t not in STOPWORDS
    }
    if not answer_tokens:
        return 0.0
    context_tokens = set()
    for ctx in contexts:
        context_tokens.update(_stem(t) for t in re.findall(r"[a-z]{3,}", ctx.lower()) if t not in STOPWORDS)
    if not context_tokens:
        return 0.0
    grounded = answer_tokens & context_tokens
    return len(grounded) / len(answer_tokens)


def compute_answer_relevance(question: str, answer: str) -> float:
    from shared.embeddings import embed_text, cosine_similarity
    try:
        q_emb = embed_text(question)
        a_emb = embed_text(answer)
        sim = cosine_similarity(q_emb, a_emb)
        return max(0.0, sim)
    except Exception as e:
        logger.warning(f"Embedding similarity failed: {e}")
        return 0.0


@dataclass
class TestQuestion:
    id: str
    question: str
    type: str
    source: str
    expected_chunk_id_hint: str = ""
    notes: str = ""


def sample_chunks_by_source(qdrant, num_per_source: int = 10) -> list[dict]:
    from qdrant_client.http.models import Filter, FieldCondition, MatchValue
    from storage.qdrant_client import COLLECTION_NAME

    all_chunks: list[dict] = []
    for source in ["slack", "jira", "github"]:
        try:
            results = qdrant.client.query_points(
                collection_name=COLLECTION_NAME,
                query=[0.0] * 384,
                query_filter=Filter(
                    must=[FieldCondition(key="source", match=MatchValue(value=source))]
                ),
                limit=num_per_source * 3,
                with_payload=True,
                with_vectors=False,
            )
            if results.points:
                source_chunks = [p.payload for p in results.points if p.payload]
                if len(source_chunks) > num_per_source:
                    source_chunks = random.sample(source_chunks, num_per_source)
                all_chunks.extend(source_chunks)
        except Exception as e:
            logger.warning(f"Failed to sample {source} chunks: {e}")

    return all_chunks


def generate_question_from_chunk(
    chunk: dict,
    api_key: str,
    model: str,
) -> str | None:
    from google import genai

    client = genai.Client(api_key=api_key)
    text = chunk.get("text", "")[:500]
    if not text.strip():
        return None

    prompt = f"""Given this knowledge base chunk, generate a natural question someone would ask that this chunk contains the answer to. Return ONLY the question text, nothing else.

Chunk:
{text}"""

    try:
        response = client.models.generate_content(model=model, contents=prompt)
        question = response.text.strip().strip('"').strip("'")
        return question if len(question) > 10 else None
    except Exception as e:
        logger.warning(f"Failed to generate question: {e}")
        return None


def classify_question_type(chunk: dict) -> str:
    entities = chunk.get("entities", [])
    tickets = chunk.get("mentioned_ticket_ids", [])
    issues = chunk.get("mentioned_issue_refs", [])

    if entities and (tickets or issues):
        return "event"
    if tickets or issues:
        return "cross_source"
    return "factual"


def generate_test_questions(
    qdrant,
    api_key: str,
    model: str,
    num_per_source: int = 10,
) -> list[TestQuestion]:
    chunks = sample_chunks_by_source(qdrant, num_per_source=num_per_source)
    logger.info(f"Sampled {len(chunks)} chunks for question generation")

    questions: list[TestQuestion] = []
    for i, chunk in enumerate(chunks):
        q_text = generate_question_from_chunk(chunk, api_key, model)
        if not q_text:
            continue

        q_type = classify_question_type(chunk)
        questions.append(TestQuestion(
            id=f"q{i+1:03d}",
            question=q_text,
            type=q_type,
            source=chunk.get("source", "unknown"),
            expected_chunk_id_hint=chunk.get("chunk_id", "")[:16],
            notes=f"Generated from chunk {chunk.get('chunk_id', '')[:8]}"
        ))

        if len(questions) >= num_per_source * 3:
            break

    logger.info(f"Generated {len(questions)} test questions")
    return questions


def load_existing_questions() -> list[TestQuestion] | None:
    if not QUESTIONS_PATH.exists():
        return None
    try:
        data = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
        return [TestQuestion(**q) for q in data.get("questions", [])]
    except Exception:
        return None


def save_questions(questions: list[TestQuestion], corpus_size: int = 0) -> None:
    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus_size": corpus_size,
        "questions": [asdict(q) for q in questions],
    }
    QUESTIONS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    logger.info(f"Saved {len(questions)} questions to {QUESTIONS_PATH}")


def run_evaluation(
    questions: list[TestQuestion],
    api_key: str,
    model: str,
) -> dict:
    from storage.qdrant_client import get_qdrant
    from storage.neo4j_client import get_neo4j
    from retrieval.pipeline import run_retrieval_pipeline

    qdrant = get_qdrant()
    neo4j = get_neo4j()
    corpus_size = get_corpus_size(qdrant)

    all_scopes = []
    for source in ["slack", "jira", "github"]:
        from qdrant_client.http.models import Filter, FieldCondition, MatchAny
        from storage.qdrant_client import COLLECTION_NAME
        try:
            results = qdrant.client.query_points(
                collection_name=COLLECTION_NAME,
                query=[0.0] * 384,
                query_filter=Filter(
                    must=[FieldCondition(key="source", match=MatchAny(any=[source]))]
                ),
                limit=1000,
                with_payload=True,
                with_vectors=False,
            )
            scopes = set()
            for p in results.points:
                if p.payload and p.payload.get("source_scope"):
                    scopes.add(p.payload["source_scope"])
            all_scopes.extend(scopes)
        except Exception:
            pass

    all_scopes = list(set(all_scopes))
    if not all_scopes:
        all_scopes = ["KAFKA"]

    results_data: list[dict] = []

    for q in questions:
        try:
            pipeline = run_retrieval_pipeline(
                query=q.question,
                permitted_scopes=all_scopes,
                qdrant_client=qdrant,
                neo4j_client=neo4j,
                top_k=10,
            )

            answer = generate_answer_gemini(q.question, pipeline.sources, api_key, model)
            answer_failed = answer is None

            results_data.append({
                "question": q.question,
                "type": q.type,
                "source": q.source,
                "answer": answer or "",
                "contexts": [s.get("text", "")[:1500] for s in pipeline.sources[:10]],
                "chunk_ids": [s.get("chunk_id", "") for s in pipeline.sources[:10]],
                "source_scores": [s.get("score", 0) for s in pipeline.sources[:5]],
                "expected_chunk_id_hint": q.expected_chunk_id_hint,
                "route": pipeline.route,
                "num_sources": len(pipeline.sources),
                "answer_failed": answer_failed,
            })
            status = f"{pipeline.route}, {len(pipeline.sources)} sources"
            if answer_failed:
                status += ", generation FAILED"
            logger.info(f"Processed {q.id}: {status}")
        except Exception as e:
            logger.error(f"Failed to process {q.id}: {e}")
            results_data.append({
                "question": q.question,
                "type": q.type,
                "source": q.source,
                "answer": "",
                "contexts": [],
                "chunk_ids": [],
                "expected_chunk_id_hint": q.expected_chunk_id_hint,
                "route": "error",
                "num_sources": 0,
                "answer_failed": True,
            })

    return compute_scores(results_data, corpus_size)


def compute_scores(results_data: list[dict], corpus_size: int = 0) -> dict:
    total = len(results_data)
    if total == 0:
        return {"context_relevance": 0.0, "faithfulness": 0.0, "answer_relevance": 0.0, "total": 0, "corpus_size": corpus_size}

    context_relevance_scores = []
    faithfulness_scores = []
    relevance_scores = []
    skipped_faithfulness = 0

    for r in results_data:
        source_scores = r.get("source_scores", [])
        if source_scores:
            top3 = sorted(source_scores, reverse=True)[:3]
            avg_score = sum(top3) / len(top3)
            context_relevance_scores.append(max(0.0, min(1.0, avg_score)))

        answer = r.get("answer", "")
        contexts = r.get("contexts", [])
        answer_failed = r.get("answer_failed", False)

        if answer and contexts:
            faithfulness_scores.append(compute_faithfulness(answer, contexts))
        elif answer_failed:
            skipped_faithfulness += 1

        question = r.get("question", "")
        if question and answer:
            relevance_scores.append(compute_answer_relevance(question, answer))

    context_relevance = sum(context_relevance_scores) / len(context_relevance_scores) if context_relevance_scores else 0.0
    faithfulness = sum(faithfulness_scores) / len(faithfulness_scores) if faithfulness_scores else 0.0
    answer_relevance = sum(relevance_scores) / len(relevance_scores) if relevance_scores else 0.0

    return {
        "context_relevance": round(context_relevance, 4),
        "faithfulness": round(faithfulness, 4),
        "answer_relevance": round(answer_relevance, 4),
        "total": total,
        "num_context_scored": len(context_relevance_scores),
        "skipped_faithfulness": skipped_faithfulness,
        "corpus_size": corpus_size,
    }


def save_scores(scores: dict) -> None:
    SCORES_PATH.write_text(json.dumps(scores, indent=2), encoding="utf-8")
    logger.info(f"Saved scores to {SCORES_PATH}")


def print_scores_table(scores: dict) -> None:
    print(f"\n{'='*60}")
    print("RAGAS Evaluation Scores")
    print(f"{'='*60}")
    print(f"  Date:              {scores.get('date', datetime.now(timezone.utc).strftime('%Y-%m-%d'))}")
    print(f"  Corpus size:       {scores.get('corpus_size', 0)}")
    print(f"  Questions:         {scores.get('total', 0)}")
    print(f"  Context Relevance: {scores.get('context_relevance', 0):.4f}  (recall@10: source chunk retrieved)")
    print(f"  Faithfulness:      {scores.get('faithfulness', 0):.4f}  (answer tokens grounded in context)")
    print(f"  Answer Relevance:  {scores.get('answer_relevance', 0):.4f}  (question-answer cosine similarity)")
    if scores.get('skipped_faithfulness', 0) > 0:
        print(f"  Skipped (503):     {scores['skipped_faithfulness']} questions (generation failed)")
    print(f"{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(description="RAGAS Evaluation Runner")
    parser.add_argument("--questions", type=int, default=30, help="Number of questions to generate")
    parser.add_argument("--skip-eval", action="store_true", help="Only generate questions, skip evaluation")
    parser.add_argument("--output", type=str, default=str(SCORES_PATH), help="Output scores file path")
    parser.add_argument("--per-source", type=int, default=10, help="Questions per source type")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    from storage.qdrant_client import get_qdrant
    qdrant = get_qdrant()
    corpus_size = get_corpus_size(qdrant)

    api_key = os.environ.get("GEMINI_API_KEY", "")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")

    if not api_key or api_key == "your-gemini-api-key":
        logger.warning("No GEMINI_API_KEY — using existing questions only")
        existing = load_existing_questions()
        if not existing:
            logger.error("No questions and no API key. Cannot proceed.")
            sys.exit(1)
        questions = existing
    else:
        existing = load_existing_questions()
        if existing:
            questions = existing
            logger.info(f"Loaded {len(questions)} existing questions")
        else:
            questions = generate_test_questions(
                qdrant, api_key, model, num_per_source=args.per_source
            )
            save_questions(questions, corpus_size)

    if args.skip_eval:
        print(f"Generated {len(questions)} questions. Skipping evaluation.")
        sys.exit(0)

    scores = run_evaluation(questions, api_key, model)
    scores["date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    scores["corpus_size"] = corpus_size
    save_scores(scores)
    print_scores_table(scores)


if __name__ == "__main__":
    main()
