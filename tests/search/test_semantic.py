"""Unit tests for search/semantic.py – blend_with_semantic and helpers."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# blend_with_semantic
# ---------------------------------------------------------------------------


class TestBlendWithSemantic:
    """Test score blending logic without touching the database."""

    def _make_result(self, obj_id: str, rank: float, **extra) -> dict:
        return {"id": obj_id, "rank": rank, "title_en": f"Item {obj_id}", **extra}

    @patch("search.semantic.get_semantic_candidates")
    @patch("search.semantic.embed_query_text", return_value=[0.0] * 384)
    def test_blends_overlapping_results(self, mock_embed, mock_candidates, settings):
        settings.SEARCH_SEMANTIC_ENABLED = True
        settings.SEMANTIC_LEXICAL_WEIGHT = 0.65
        settings.SEMANTIC_SEMANTIC_WEIGHT = 0.35
        settings.SEMANTIC_CANDIDATE_LIMIT = 100

        # Object A appears in both lexical and semantic
        mock_candidates.return_value = [("A", 0.9), ("B", 0.6)]

        lexical_results = [
            self._make_result("A", 10.0),
            self._make_result("C", 5.0),
        ]

        from search.semantic import blend_with_semantic

        blended = blend_with_semantic(
            provider_name="content_nodes",
            query="education",
            lexical_results=lexical_results,
            fetch_by_ids=lambda ids, **kw: [],
            limit=10,
        )

        id_order = [r["id"] for r in blended]
        # A has highest lexical AND semantic – must be first
        assert id_order[0] == "A"
        # All original lexical results must be in output
        assert set(id_order) >= {"A", "C"}

    @patch("search.semantic.get_semantic_candidates")
    @patch("search.semantic.embed_query_text", return_value=[0.0] * 384)
    def test_returns_lexical_on_empty_candidates(
        self, mock_embed, mock_candidates, settings
    ):
        settings.SEARCH_SEMANTIC_ENABLED = True
        settings.SEMANTIC_LEXICAL_WEIGHT = 0.65
        settings.SEMANTIC_SEMANTIC_WEIGHT = 0.35
        settings.SEMANTIC_CANDIDATE_LIMIT = 100

        mock_candidates.return_value = []

        lexical_results = [self._make_result("X", 1.0)]

        from search.semantic import blend_with_semantic

        result = blend_with_semantic(
            provider_name="content_nodes",
            query="trade",
            lexical_results=lexical_results,
            fetch_by_ids=lambda ids, **kw: [],
            limit=10,
        )

        assert result == lexical_results

    @patch(
        "search.semantic.get_semantic_candidates",
        side_effect=RuntimeError("model down"),
    )
    @patch("search.semantic.embed_query_text", return_value=[0.0] * 384)
    def test_falls_back_to_lexical_on_error(
        self, mock_embed, mock_candidates, settings
    ):
        settings.SEARCH_SEMANTIC_ENABLED = True
        settings.SEMANTIC_LEXICAL_WEIGHT = 0.65
        settings.SEMANTIC_SEMANTIC_WEIGHT = 0.35
        settings.SEMANTIC_CANDIDATE_LIMIT = 100

        lexical_results = [self._make_result("Y", 2.0)]

        from search.semantic import blend_with_semantic

        result = blend_with_semantic(
            provider_name="content_nodes",
            query="health",
            lexical_results=lexical_results,
            fetch_by_ids=lambda ids, **kw: [],
            limit=10,
        )

        assert result == lexical_results

    @patch("search.semantic.get_semantic_candidates")
    @patch("search.semantic.embed_query_text", return_value=[0.0] * 384)
    def test_includes_semantic_only_above_threshold(
        self, mock_embed, mock_candidates, settings
    ):
        settings.SEARCH_SEMANTIC_ENABLED = True
        settings.SEMANTIC_LEXICAL_WEIGHT = 0.65
        settings.SEMANTIC_SEMANTIC_WEIGHT = 0.35
        settings.SEMANTIC_CANDIDATE_LIMIT = 100

        # "SEM_ONLY" appears only in semantic with high similarity
        mock_candidates.return_value = [("SEM_ONLY", 0.9)]

        lexical_results = [self._make_result("LEX", 5.0)]

        fetched = [self._make_result("SEM_ONLY", 0.0)]
        fetch_fn = MagicMock(return_value=fetched)

        from search.semantic import blend_with_semantic

        result = blend_with_semantic(
            provider_name="content_nodes",
            query="semantic hit",
            lexical_results=lexical_results,
            fetch_by_ids=fetch_fn,
            limit=10,
        )

        ids = [r["id"] for r in result]
        assert "SEM_ONLY" in ids
        fetch_fn.assert_called_once_with(["SEM_ONLY"])

    @patch("search.semantic.get_semantic_candidates")
    @patch("search.semantic.embed_query_text", return_value=[0.0] * 384)
    def test_excludes_semantic_only_below_threshold(
        self, mock_embed, mock_candidates, settings
    ):
        """Semantic-only candidates with low similarity should NOT be included."""
        settings.SEARCH_SEMANTIC_ENABLED = True
        settings.SEMANTIC_LEXICAL_WEIGHT = 0.65
        settings.SEMANTIC_SEMANTIC_WEIGHT = 0.35
        settings.SEMANTIC_CANDIDATE_LIMIT = 100

        # Similarity 0.5 is below the 0.75 threshold for semantic-only inclusion
        mock_candidates.return_value = [("LOW_SIM", 0.5)]

        lexical_results = [self._make_result("LEX", 5.0)]
        fetch_fn = MagicMock(return_value=[])

        from search.semantic import blend_with_semantic

        result = blend_with_semantic(
            provider_name="content_nodes",
            query="weak match",
            lexical_results=lexical_results,
            fetch_by_ids=fetch_fn,
            limit=10,
        )

        ids = [r["id"] for r in result]
        assert "LOW_SIM" not in ids
        fetch_fn.assert_not_called()

    @patch("search.semantic.get_semantic_candidates")
    @patch("search.semantic.embed_query_text", return_value=[0.0] * 384)
    def test_limit_respected(self, mock_embed, mock_candidates, settings):
        settings.SEARCH_SEMANTIC_ENABLED = True
        settings.SEMANTIC_LEXICAL_WEIGHT = 0.65
        settings.SEMANTIC_SEMANTIC_WEIGHT = 0.35
        settings.SEMANTIC_CANDIDATE_LIMIT = 100

        mock_candidates.return_value = [(str(i), 0.8) for i in range(20)]

        lexical_results = [self._make_result(str(i), float(i)) for i in range(20)]

        from search.semantic import blend_with_semantic

        result = blend_with_semantic(
            provider_name="content_nodes",
            query="many results",
            lexical_results=lexical_results,
            fetch_by_ids=lambda ids, **kw: [],
            limit=5,
        )

        assert len(result) == 5


# ---------------------------------------------------------------------------
# Provider-level semantic flag gate tests
# ---------------------------------------------------------------------------


class TestProviderSemanticGating:
    """Verify that providers call blend_with_semantic only when the flag is on."""

    @patch("search.providers.content_nodes.blend_with_semantic")
    def test_content_node_skips_blend_when_disabled(self, mock_blend, settings):
        settings.SEARCH_SEMANTIC_ENABLED = False

        from django.db import connection

        from search.providers.content_nodes import ContentNodeSearchProvider

        provider = ContentNodeSearchProvider()

        with patch.object(provider, "_search_postgres", return_value=[]):
            with patch.object(connection, "vendor", "postgresql"):
                provider.search("test query", limit=5)

        mock_blend.assert_not_called()

    @patch("search.providers.content_nodes.blend_with_semantic")
    def test_content_node_calls_blend_when_enabled(self, mock_blend, settings):
        settings.SEARCH_SEMANTIC_ENABLED = True
        mock_blend.return_value = []

        from django.db import connection

        from search.providers.content_nodes import ContentNodeSearchProvider

        provider = ContentNodeSearchProvider()

        with patch.object(provider, "_search_postgres", return_value=[]):
            with patch("django.db.connection") as mock_conn:
                mock_conn.vendor = "postgresql"
                # We need to patch at the module level
                import search.providers.content_nodes as module

                with patch.object(module.connection, "vendor", "postgresql"):
                    provider.search("education")

        mock_blend.assert_called_once()


# ---------------------------------------------------------------------------
# Publish hook tests
# ---------------------------------------------------------------------------


class TestPublishHook:
    """Verify _enqueue_semantic_index_on_commit behaves correctly."""

    def test_skips_when_flag_disabled(self, settings):
        settings.SEARCH_SEMANTIC_ENABLED = False

        from workflow.services import _enqueue_semantic_index_on_commit

        mock_obj = MagicMock()
        mock_obj.__class__.__name__ = "ContentNode"

        with patch("workflow.services.transaction") as mock_tx:
            _enqueue_semantic_index_on_commit(mock_obj, None)
            mock_tx.on_commit.assert_not_called()

    def test_skips_for_unsupported_model(self, settings):
        settings.SEARCH_SEMANTIC_ENABLED = True

        from workflow.services import _enqueue_semantic_index_on_commit

        mock_obj = MagicMock()
        mock_obj.__class__.__name__ = "ResearcherApplication"

        with patch("workflow.services.transaction") as mock_tx:
            _enqueue_semantic_index_on_commit(mock_obj, None)
            mock_tx.on_commit.assert_not_called()

    def test_enqueues_for_content_node(self, settings):
        settings.SEARCH_SEMANTIC_ENABLED = True

        from workflow.services import _enqueue_semantic_index_on_commit

        mock_obj = MagicMock()
        mock_obj.__class__.__name__ = "ContentNode"
        mock_obj.id = "AAAAAAAAAAAAAAAAAAAAAAAAAAA"

        with patch("workflow.services.transaction") as mock_tx:
            with patch(
                "search.tasks.index_content_for_semantic_search_async"
            ) as mock_task:
                _enqueue_semantic_index_on_commit(mock_obj, None)
                mock_tx.on_commit.assert_called_once()

    def test_resolve_provider_name_mapping(self):
        from content.models import ContentNode
        from kpi.models import KPI, KPIWithTrends
        from superset_integration.models import Dashboard, Dataset
        from workflow.services import _resolve_search_provider_name

        assert _resolve_search_provider_name(ContentNode) == "content_nodes"
        assert _resolve_search_provider_name(Dataset) == "datasets"
        assert _resolve_search_provider_name(Dashboard) == "dashboards"
        assert _resolve_search_provider_name(KPI) == "kpis"
        assert _resolve_search_provider_name(KPIWithTrends) == "kpi_with_trends"

    def test_resolve_provider_name_unknown(self):
        from workflow.services import _resolve_search_provider_name

        class UnknownModel:
            pass

        assert _resolve_search_provider_name(UnknownModel) is None
