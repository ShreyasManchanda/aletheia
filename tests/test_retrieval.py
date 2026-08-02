import os
import pytest
from unittest.mock import MagicMock, patch, call

os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["QDRANT_URL"] = os.environ.get("QDRANT_URL", "http://localhost:6333")
os.environ["DATABASE_URL"] = os.environ.get("DATABASE_URL", "postgresql://aletheia:aletheia@localhost:5432/aletheia")
os.environ["NEO4J_URL"] = os.environ.get("NEO4J_URL", "bolt://localhost:7687")
os.environ["NEO4J_PASSWORD"] = os.environ.get("NEO4J_PASSWORD", "aletheia_password")


class TestClassifier:
    def test_classify_jira_ticket_returns_factual(self):
        from retrieval.classifier import classify, QueryRoute
        
        result = classify("What is the status of KAFKA-1234?")
        
        assert result.route == QueryRoute.FACTUAL
        assert "KAFKA-1234" in result.ticket_ids
    
    def test_classify_event_pattern_returns_event(self):
        from retrieval.classifier import classify, QueryRoute
        
        result = classify("What happened with the Kafka upgrade?")
        
        assert result.route == QueryRoute.EVENT
        assert result.is_event_pattern is True
    
    def test_classify_empty_query_returns_general(self):
        from retrieval.classifier import classify, QueryRoute
        
        result = classify("")
        
        assert result.route == QueryRoute.GENERAL
    
    def test_classify_general_query_returns_general(self):
        from retrieval.classifier import classify, QueryRoute
        
        result = classify("Tell me about microservices architecture")
        
        assert result.route == QueryRoute.GENERAL
    
    def test_extract_entities_uses_normalize(self):
        from retrieval.classifier import extract_query_entities
        from shared.normalize import normalize_entity
        
        entities = extract_query_entities("something about Kafka and Connect Framework")
        
        assert len(entities) > 0
        for e in entities:
            expected = normalize_entity(e)
            assert e == expected or e.lower() == expected

    def test_hero_share_session_entities(self):
        from retrieval.classifier import classify, extract_query_entities, QueryRoute

        query = "What happened with the share session errors?"
        entities = extract_query_entities(query)
        result = classify(query)

        assert "sharesession" in entities
        assert "what" not in entities
        assert result.route == QueryRoute.EVENT
        assert result.is_event_pattern is True

    def test_event_with_ticket_stays_event(self):
        from retrieval.classifier import classify, QueryRoute

        result = classify("What happened with KAFKA-20720?")

        assert result.route == QueryRoute.EVENT
        assert "KAFKA-20720" in result.ticket_ids
        assert result.is_event_pattern is True


class TestHybridSearch:
    def test_hybrid_search_returns_results(self):
        from retrieval.hybrid_search import hybrid_search, BM25Scorer
        
        mock_qdrant = MagicMock()
        mock_qdrant.search.return_value = [
            {"chunk_id": "chunk-1", "text": "KAFKA ticket about broker configuration", "score": 0.85, "source": "jira"},
            {"chunk_id": "chunk-2", "text": "Discussion about Kafka brokers", "score": 0.75, "source": "slack"},
        ]
        
        filter_mock = MagicMock()
        
        results = hybrid_search(
            query="Kafka broker configuration",
            qdrant_client=mock_qdrant,
            scope_filter=filter_mock,
            top_k=5,
        )
        
        assert isinstance(results, list)
        mock_qdrant.search.assert_called_once()
    
    def test_bm25_scorer_basic(self):
        from retrieval.hybrid_search import BM25Scorer
        
        scorer = BM25Scorer()
        
        query_tokens = ["kafka", "broker"]
        doc_tokens = ["kafka", "broker", "configuration"]
        avg_doc_len = 10.0
        num_docs = 100
        doc_freqs = {"kafka": 10, "broker": 15}
        
        score = scorer.score(query_tokens, doc_tokens, avg_doc_len, num_docs, doc_freqs)
        
        assert isinstance(score, float)
        assert score > 0
    
    def test_reciprocal_rank_fusion(self):
        from retrieval.hybrid_search import reciprocal_rank_fusion
        
        dense_results = [
            {"chunk_id": "a", "score": 0.9},
            {"chunk_id": "b", "score": 0.8},
            {"chunk_id": "c", "score": 0.7},
        ]
        
        bm25_results = [
            {"chunk_id": "b", "bm25_score": 3.5},
            {"chunk_id": "d", "bm25_score": 2.8},
            {"chunk_id": "a", "bm25_score": 2.1},
        ]
        
        merged = reciprocal_rank_fusion(dense_results, bm25_results, k=60)
        
        assert len(merged) == 4
        chunk_ids = [r["chunk_id"] for r in merged]
        assert "a" in chunk_ids
        assert "d" in chunk_ids


class TestGraphExpander:
    def test_expand_returns_hybrid_on_empty_neighbors(self):
        from retrieval.graph_expander import expand_with_graph
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = True
        mock_neo4j._run.return_value = []
        
        hybrid_results = [
            {"chunk_id": "chunk-1", "score": 0.9, "text": "test"},
            {"chunk_id": "chunk-2", "score": 0.8, "text": "test2"},
        ]
        
        expanded = expand_with_graph(
            hybrid_results=hybrid_results,
            neo4j_client=mock_neo4j,
            permitted_scopes=["KAFKA", "Cincidents"],
            max_hops=1,
        )
        
        assert isinstance(expanded, list)
        assert len(expanded) >= len(hybrid_results)
    
    def test_expand_respects_degree_cap(self):
        from retrieval.graph_expander import expand_with_graph, _get_neighbors_capped
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = True
        
        mock_neo4j._run.return_value = [
            {"chunk_id": f"neighbor-{i}"} for i in range(100)
        ]
        
        results = _get_neighbors_capped(mock_neo4j, "test-chunk", 1)
        
        mock_neo4j._run.assert_called_once()
        query = mock_neo4j._run.call_args[0][0]
        assert "LIMIT" in query.upper()


class TestContextAssembler:
    def test_assemble_context_empty_chunks(self):
        from retrieval.context_assembler import assemble_context
        
        context, sources = assemble_context([])
        
        assert context == "No relevant documents found."
        assert sources == []
    
    def test_assemble_context_groups_by_doc_id(self):
        from retrieval.context_assembler import assemble_context
        
        chunks = [
            {"chunk_id": "a", "source_doc_id": "doc-1", "chunk_index": 2, "text": "second part", "score": 0.9},
            {"chunk_id": "b", "source_doc_id": "doc-1", "chunk_index": 1, "text": "first part", "score": 0.5},
            {"chunk_id": "c", "source_doc_id": "doc-2", "chunk_index": 1, "text": "other doc", "score": 0.1},
        ]
        
        context, sources = assemble_context(chunks, max_tokens=10000)
        
        assert len(sources) == 3
        # Assembler selects by score (not chunk_index). Both doc-1 chunks must be present.
        doc1 = [s for s in sources if s.get("source_doc_id") == "doc-1"]
        assert {s["chunk_index"] for s in doc1} == {1, 2}
        assert sources[0]["chunk_id"] == "a"  # highest score first
    
    def test_assemble_context_respects_token_limit(self):
        from retrieval.context_assembler import assemble_context
        
        long_text = "This is a long text. " * 1000
        chunks = [
            {"chunk_id": "a", "source_doc_id": "doc-1", "chunk_index": 1, "text": long_text},
            {"chunk_id": "b", "source_doc_id": "doc-2", "chunk_index": 1, "text": long_text},
        ]
        
        context, sources = assemble_context(chunks, max_tokens=100)
        
        assert len(sources) <= 2


class TestPipeline:
    def test_pipeline_scope_filter_built_before_search(self):
        from retrieval.pipeline import run_retrieval_pipeline
        from qdrant_client.http.models import Filter
        
        call_log = []
        
        mock_qdrant = MagicMock()
        def track_search(*args, **kwargs):
            call_log.append(("qdrant_search", kwargs.get("scope_filter")))
            return [{"chunk_id": "t1", "text": "test", "score": 0.9, "source": "jira"}]
        mock_qdrant.search.side_effect = track_search
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = False
        
        with patch("retrieval.pipeline.get_reranker") as mock_reranker_fn:
            mock_reranker = MagicMock()
            mock_reranker.rerank.return_value = [{"chunk_id": "t1", "text": "test", "final_score": 0.9}]
            mock_reranker_fn.return_value = mock_reranker
            
            result = run_retrieval_pipeline(
                query="test query",
                permitted_scopes=["scope-a", "scope-b"],
                qdrant_client=mock_qdrant,
                neo4j_client=mock_neo4j,
                top_k=5,
            )
        
        assert len(call_log) == 1
        assert call_log[0][0] == "qdrant_search"
        scope_filter = call_log[0][1]
        assert scope_filter is not None
        assert isinstance(scope_filter, Filter)
    
    def test_pipeline_graceful_degradation_no_neighbors(self):
        mock_qdrant = MagicMock()
        mock_qdrant.search.return_value = [
            {"chunk_id": "test-1", "text": "test content", "score": 0.9, "source": "jira"}
        ]
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = True
        mock_neo4j._run.return_value = []
        
        with patch("retrieval.pipeline.get_reranker") as mock_get_reranker:
            mock_reranker = MagicMock()
            mock_reranker.rerank.return_value = [
                {"chunk_id": "test-1", "text": "test content", "final_score": 0.9}
            ]
            mock_get_reranker.return_value = mock_reranker
            
            from retrieval.pipeline import run_retrieval_pipeline
            
            result = run_retrieval_pipeline(
                query="test query",
                permitted_scopes=["test-scope"],
                qdrant_client=mock_qdrant,
                neo4j_client=mock_neo4j,
                top_k=5,
            )
        
        assert len(result.sources) >= 1
        assert result.answer_context != ""
    
    def test_pipeline_returns_correct_structure(self):
        mock_qdrant = MagicMock()
        mock_qdrant.search.return_value = [
            {"chunk_id": "test-1", "text": "test content", "score": 0.9, "source": "jira"}
        ]
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = False
        
        with patch("retrieval.pipeline.get_reranker") as mock_get_reranker:
            mock_reranker = MagicMock()
            mock_reranker.rerank.return_value = [
                {"chunk_id": "test-1", "text": "test content", "final_score": 0.9, "source": "jira"}
            ]
            mock_get_reranker.return_value = mock_reranker
            
            from retrieval.pipeline import run_retrieval_pipeline, PipelineResult
            
            result = run_retrieval_pipeline(
                query="test query",
                permitted_scopes=["test-scope"],
                qdrant_client=mock_qdrant,
                neo4j_client=mock_neo4j,
                top_k=5,
            )
        
        assert isinstance(result.answer_context, str)
        assert isinstance(result.sources, list)
        assert isinstance(result.route, str)
        assert isinstance(result.entities, list)
    
    def test_pipeline_event_query_calls_reconstructor(self):
        mock_qdrant = MagicMock()
        mock_qdrant.search.return_value = [
            {"chunk_id": "t1", "text": "test", "score": 0.9, "source": "jira"}
        ]
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = True
        mock_neo4j._run.return_value = []
        
        with patch("retrieval.pipeline.reconstruct_event_timeline") as mock_recon:
            mock_recon.return_value = ([], [{"chunk_id": "t1", "text": "test", "score": 0.9}])
            
            with patch("retrieval.pipeline.get_reranker") as mock_reranker_fn:
                mock_reranker = MagicMock()
                mock_reranker.rerank.return_value = [{"chunk_id": "t1", "text": "test", "final_score": 0.9}]
                mock_reranker_fn.return_value = mock_reranker
                
                from retrieval.pipeline import run_retrieval_pipeline, QueryRoute
                
                result = run_retrieval_pipeline(
                    query="What happened with the Kafka upgrade?",
                    permitted_scopes=["test-scope"],
                    qdrant_client=mock_qdrant,
                    neo4j_client=mock_neo4j,
                    top_k=5,
                )
            
            mock_recon.assert_called_once()
            assert result.timeline == []

    def test_pipeline_no_fake_timeline(self):
        mock_qdrant = MagicMock()
        mock_qdrant.search.return_value = [
            {"chunk_id": "t1", "text": "test", "score": 0.9, "source": "jira"}
        ]

        mock_neo4j = MagicMock()
        mock_neo4j._connected = True

        with patch("retrieval.pipeline.reconstruct_event_timeline") as mock_recon:
            mock_recon.return_value = ([], [{"chunk_id": "t1", "text": "test", "score": 0.9}])

            with patch("retrieval.pipeline.get_reranker") as mock_reranker_fn:
                mock_reranker = MagicMock()
                mock_reranker.rerank.return_value = [
                    {"chunk_id": "t1", "text": "test", "final_score": 0.9}
                ]
                mock_reranker_fn.return_value = mock_reranker

                from retrieval.pipeline import run_retrieval_pipeline

                result = run_retrieval_pipeline(
                    query="What happened with the Kafka upgrade?",
                    permitted_scopes=["test-scope"],
                    qdrant_client=mock_qdrant,
                    neo4j_client=mock_neo4j,
                    top_k=5,
                )

        assert result.timeline == []
        mock_recon.assert_called_once()


class TestReranker:
    def test_reranker_returns_top_k(self):
        from retrieval.reranker import Reranker
        
        reranker = Reranker()
        reranker._loaded = True
        reranker._model = MagicMock()
        reranker._model.predict.return_value = [0.9, 0.8, 0.7, 0.6, 0.5]
        
        chunks = [
            {"chunk_id": f"chunk-{i}", "text": f"text {i}", "score": 0.5}
            for i in range(5)
        ]
        
        results = reranker.rerank("test query", chunks, top_k=3)
        
        assert len(results) <= 3
    
    def test_reranker_handles_empty_chunks(self):
        from retrieval.reranker import Reranker
        
        reranker = Reranker()
        
        results = reranker.rerank("test query", [], top_k=5)
        
        assert results == []


class TestReconstructor:
    def test_reconstructor_returns_timeline_and_merged(self):
        from events.reconstructor import reconstruct_event_timeline
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = True
        mock_neo4j._run.return_value = []
        
        hybrid_results = [{"chunk_id": "h1", "text": "test", "score": 0.8}]
        
        timeline, merged = reconstruct_event_timeline(
            neo4j_client=mock_neo4j,
            event_entities=["kafka"],
            permitted_scopes=["test-scope"],
            hybrid_results=hybrid_results,
        )
        
        assert isinstance(timeline, list)
        assert isinstance(merged, list)
    
    def test_reconstructor_sql_has_limit(self):
        from events.reconstructor import reconstruct_event_timeline
        
        mock_neo4j = MagicMock()
        mock_neo4j._connected = True
        
        mock_neo4j._run.return_value = [
            {"event_id": "e1", "title": "Test Event", "started_at": "2026-01-01", "hits": 1}
        ]
        
        hybrid_results = [{"chunk_id": "h1", "text": "test", "score": 0.8}]
        
        reconstruct_event_timeline(
            neo4j_client=mock_neo4j,
            event_entities=["kafka"],
            permitted_scopes=["test-scope"],
            hybrid_results=hybrid_results,
        )
        
        calls = mock_neo4j._run.call_args_list
        for call in calls:
            query = call[0][0]
            assert "LIMIT" in query.upper()

    def test_reconstruct_from_hybrid_chunks(self):
        from events.reconstructor import reconstruct_event_timeline

        mock_neo4j = MagicMock()
        mock_neo4j._connected = True

        def _run(query, params=None):
            q = query.upper()
            if "CHUNK_ID IN" in q.replace("\n", " "):
                return [{
                    "event_id": "evt-1",
                    "title": "Share Session",
                    "started_at": "2026-06-19",
                    "hits": 2,
                }]
            if "PRIMARY_ENTITIES" in q:
                return []
            if "PART_OF" in q and "SOURCE_SCOPE" in q:
                return [{
                    "chunk_id": "h1",
                    "source": "slack",
                    "source_scope": "Cincidents",
                    "created_at": "2026-06-19T10:00:00+00:00",
                }]
            return []

        mock_neo4j._run.side_effect = _run

        timeline, merged = reconstruct_event_timeline(
            neo4j_client=mock_neo4j,
            event_entities=[],
            permitted_scopes=["Cincidents"],
            hybrid_results=[{"chunk_id": "h1", "text": "share session", "score": 0.9}],
        )

        assert len(timeline) == 1
        assert timeline[0]["from_timeline"] is True
        assert timeline[0]["event_id"] == "evt-1"
        assert timeline[0]["event_title"] == "Share Session"
        assert any(m.get("chunk_id") == "h1" for m in merged)
