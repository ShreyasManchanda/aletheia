# evaluation/

Owns the RAGAS evaluation suite and adaptive test question generation. Used during development to measure and improve retrieval quality. Not part of the production runtime.

## Responsibility

Generate test questions from actual ingested content. Run RAGAS evaluation across three metrics. Publish scores. Track changes across pipeline versions.

## Dependencies

```
Receives from:   Qdrant → random chunks sampled for test question generation
                 retrieval/ → full pipeline runs for each test question
                 Gemini Flash → generates questions from sampled chunks
Produces for:    README.md → RAGAS scores published here
                 test_questions.json → stored generated questions for reproducibility
Shared contract: Uses the same retrieval pipeline as production — evaluation/run_ragas.py
                 calls retrieval/ directly, not a mock. Scores reflect real pipeline quality.
Must not import: ingestion/connectors/, worker/, setup/
```

## Files

```
test_questions.json   ← stored adaptive test cases (regenerated as data grows)
run_ragas.py          ← main evaluation runner, generates questions + runs RAGAS
```

## RAGAS Metrics

Three metrics, all reference-free (no ground truth labels needed):
- **Context Relevance** (Reranker scores): average `final_score` from top-3 retrieved sources, clipped to [0,1]. Uses cross-encoder reranker scores that directly measure query-context relevance. Higher = more relevant context.
- **Faithfulness** (Token grounding): what fraction of answer non-stopword tokens appear in the retrieved context? Measures whether the LLM answer is grounded in sources, not hallucinated.
- **Answer Relevance** (Cosine similarity): BGE embedding similarity between question and answer. Measures whether the answer semantically addresses what was asked.

Generation: Gemini `gemini-2.5-flash-lite` via `google.genai` SDK. Questions with 503 errors are skipped for faithfulness/relevance scoring.

## Adaptive Test Generation

Test questions are generated from actual ingested content — not hardcoded. Process:
1. Sample random chunks from Qdrant (stratified by source: Slack, Jira, GitHub)
2. For each chunk, call Gemini Flash to generate a natural question about its content
3. Run the full retrieval pipeline with that question
4. Assert the source chunk appears in the top-10 retrieved results
5. Pass question + retrieved context + generated answer to RAGAS for scoring

Target: 25-30 test questions. Must cover all three query types:
- Event queries (at least 8): "What happened with X?" style — tests event reconstruction path
- Factual lookups (at least 10): "What is our policy on X?" style — tests hybrid search path
- Cross-source queries (at least 7): "What did the team decide about X?" — tests graph expansion path

## Score Publishing

After every evaluation run, update the RAGAS scores table in README.md. Include:
- Date of evaluation run
- Corpus size at time of evaluation
- Context Relevance score
- Faithfulness score
- Answer Relevance score
- What pipeline change (if any) preceded this run

Scores must be tied to pipeline changes. If you change the retrieval pipeline, run evaluation before and after. The score delta justifies or rejects the change.

## Regenerating Test Questions

Regenerate test_questions.json when corpus_size grows by more than 200 documents. Old questions may reference content no longer representative of the full corpus. Commit the regenerated file.

## What This Module Does NOT Do

Does not test the ingestion pipeline — that is tests/.
Does not run in production — evaluation is a development tool.
Does not generate synthetic training data — it evaluates retrieval quality on real ingested content.
Does not replace tests/ — RAGAS measures quality, tests/ asserts correctness and security invariants. Both are needed.
