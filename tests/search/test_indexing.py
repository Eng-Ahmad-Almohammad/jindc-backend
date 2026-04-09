"""Unit tests for search/indexing.py – text builders and index logic."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from search.indexing import (
    TEXT_BUILDERS,
    _build_text_for_content_node,
    _build_text_for_dashboard,
    _build_text_for_dataset,
    _build_text_for_kpi,
    _build_text_for_kpi_with_trends,
    _compute_text_hash,
    deactivate_embeddings_for_object,
    index_content_object,
)

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _node(name_en="Education", name_ar="التعليم", desc_en="", desc_ar="", parent=None):
    n = MagicMock()
    n.name_en = name_en
    n.name_ar = name_ar
    n.description_en = desc_en
    n.description_ar = desc_ar
    n.parent = parent
    return n


def _dataset(name_en="Population", name_ar="السكان", node=None):
    d = MagicMock()
    d.name_en = name_en
    d.name_ar = name_ar
    d.node = node
    return d


def _dashboard(name_en="Dashboard 1", name_ar="لوحة ١"):
    d = MagicMock()
    d.name_en = name_en
    d.name_ar = name_ar
    return d


def _kpi(
    name_en="GDP", name_ar="الناتج المحلي", desc_en="Gross domestic product", desc_ar=""
):
    k = MagicMock()
    k.name_en = name_en
    k.name_ar = name_ar
    k.description_en = desc_en
    k.description_ar = desc_ar
    return k


def _kpi_wt(
    name_en="Inflation",
    name_ar="التضخم",
    desc_en="",
    desc_ar="",
    source_en="World Bank",
    source_ar="البنك الدولي",
):
    k = MagicMock()
    k.name_en = name_en
    k.name_ar = name_ar
    k.description_en = desc_en
    k.description_ar = desc_ar
    k.source_en = source_en
    k.source_ar = source_ar
    return k


# ---------------------------------------------------------------------------
# Text builder tests
# ---------------------------------------------------------------------------


class TestTextBuilders:
    """Verify that per-provider text builders produce meaningful, non-empty output."""

    def test_content_node_basic(self):
        obj = _node(name_en="Health", name_ar="الصحة", desc_en="Public health services")
        text = _build_text_for_content_node(obj)
        assert "Health" in text
        assert "الصحة" in text
        assert "Public health services" in text

    def test_content_node_with_parent(self):
        parent = _node(name_en="Government", name_ar="الحكومة")
        obj = _node(name_en="Ministry", name_ar="وزارة", parent=parent)
        text = _build_text_for_content_node(obj)
        assert "Government" in text
        assert "الحكومة" in text

    def test_content_node_no_desc(self):
        obj = _node(name_en="Economy", name_ar="الاقتصاد")
        text = _build_text_for_content_node(obj)
        assert "Economy" in text
        assert "الاقتصاد" in text

    def test_dataset_with_node(self):
        node = _node(name_en="Folder", name_ar="مجلد")
        obj = _dataset(name_en="Census 2023", name_ar="تعداد 2023", node=node)
        text = _build_text_for_dataset(obj)
        assert "Census 2023" in text
        assert "Folder" in text

    def test_dataset_no_node(self):
        obj = _dataset(name_en="Trade", name_ar="التجارة", node=None)
        text = _build_text_for_dataset(obj)
        assert "Trade" in text

    def test_dashboard(self):
        obj = _dashboard(name_en="Economic Dashboard", name_ar="لوحة اقتصادية")
        text = _build_text_for_dashboard(obj)
        assert "Economic Dashboard" in text
        assert "لوحة اقتصادية" in text

    def test_kpi(self):
        obj = _kpi(name_en="Unemployment Rate", desc_en="Percentage of unemployed")
        text = _build_text_for_kpi(obj)
        assert "Unemployment Rate" in text
        assert "Percentage of unemployed" in text

    def test_kpi_with_trends(self):
        obj = _kpi_wt(name_en="CPI", source_en="IMF")
        text = _build_text_for_kpi_with_trends(obj)
        assert "CPI" in text
        assert "IMF" in text

    def test_all_providers_registered(self):
        """Every known provider must have a text builder."""
        for provider in (
            "content_nodes",
            "datasets",
            "dashboards",
            "kpis",
            "kpi_with_trends",
        ):
            assert (
                provider in TEXT_BUILDERS
            ), f"Missing builder for provider '{provider}'"

    def test_none_fields_skipped(self):
        """Builder must not crash when optional fields are None."""
        obj = _node(name_en="Test", name_ar=None, desc_en=None, desc_ar=None)
        text = _build_text_for_content_node(obj)
        assert "Test" in text

    def test_empty_object_returns_empty_string(self):
        obj = _node(name_en=None, name_ar=None, desc_en=None, desc_ar=None)
        text = _build_text_for_content_node(obj)
        assert text == ""


# ---------------------------------------------------------------------------
# _compute_text_hash
# ---------------------------------------------------------------------------


class TestComputeTextHash:
    def test_deterministic(self):
        h1 = _compute_text_hash("hello world")
        h2 = _compute_text_hash("hello world")
        assert h1 == h2

    def test_different_texts_give_different_hashes(self):
        assert _compute_text_hash("foo") != _compute_text_hash("bar")

    def test_length_64(self):
        h = _compute_text_hash("test")
        assert len(h) == 64

    def test_arabic_text(self):
        h = _compute_text_hash("الاقتصاد الوطني")
        assert len(h) == 64


# ---------------------------------------------------------------------------
# index_content_object (unit – mocked DB + embedding)
# ---------------------------------------------------------------------------


class TestIndexContentObject:
    """Unit tests for index_content_object using mocked dependencies."""

    @patch("search.indexing._load_object")
    @patch("search.indexing.embed_passage_text", return_value=[0.1] * 384)
    @patch("search.models.SearchEmbedding.objects")
    def test_indexes_new_object(self, mock_manager, mock_embed, mock_load):
        obj = _node(name_en="Education", name_ar="التعليم")
        mock_load.return_value = obj
        mock_filter = MagicMock()
        mock_manager.filter.return_value = mock_filter
        mock_filter.first.return_value = None  # no existing embedding
        mock_manager.update_or_create.return_value = (MagicMock(), True)

        index_content_object(
            provider="content_nodes", object_id="AAAAAAAAAAAAAAAAAAAAAAAAAAA"
        )

        mock_embed.assert_called_once()
        mock_manager.update_or_create.assert_called_once()

    @patch("search.indexing._load_object")
    @patch("search.indexing.embed_passage_text", return_value=[0.1] * 384)
    @patch("search.models.SearchEmbedding.objects")
    def test_skips_unchanged_embedding(self, mock_manager, mock_embed, mock_load):
        """Short-circuits if the text hash already matches an active latest embedding."""
        obj = _node(name_en="Health", name_ar="الصحة")
        mock_load.return_value = obj

        from search.indexing import _compute_text_hash

        text = _build_text_for_content_node(obj)
        existing = MagicMock()
        existing.text_hash = _compute_text_hash(text)
        existing.is_latest_published = True

        mock_filter = MagicMock()
        mock_manager.filter.return_value = mock_filter
        mock_filter.first.return_value = existing

        index_content_object(
            provider="content_nodes", object_id="AAAAAAAAAAAAAAAAAAAAAAAAAAB"
        )

        mock_embed.assert_not_called()
        mock_manager.update_or_create.assert_not_called()

    @patch("search.indexing._load_object", return_value=None)
    def test_handles_missing_object_gracefully(self, mock_load):
        """Should not crash when the object does not exist."""
        index_content_object(
            provider="content_nodes", object_id="MISSING000000000000000000000"
        )

    @patch("search.indexing._load_object")
    @patch("search.indexing.embed_passage_text", return_value=[0.1] * 384)
    @patch("search.models.SearchEmbedding.objects")
    def test_marks_previous_version_inactive(self, mock_manager, mock_embed, mock_load):
        obj = _node(name_en="Trade", name_ar="التجارة")
        mock_load.return_value = obj

        mock_filter = MagicMock()
        mock_manager.filter.return_value = mock_filter
        mock_filter.first.return_value = None
        mock_manager.update_or_create.return_value = (MagicMock(), True)
        mock_filter.update.return_value = 1

        index_content_object(
            provider="content_nodes",
            object_id="AAAAAAAAAAAAAAAAAAAAAAAAAAC",
            previous_object_id="AAAAAAAAAAAAAAAAAAAAAAAAAAD",
        )

        # update called to deactivate old version
        mock_filter.update.assert_called_once()

    def test_unknown_provider_does_not_crash(self):
        """Unknown provider key should log a warning and return."""
        index_content_object(provider="unknown_provider", object_id="XYZ")


# ---------------------------------------------------------------------------
# deactivate_embeddings_for_object
# ---------------------------------------------------------------------------


class TestDeactivateEmbeddings:
    @patch("search.models.SearchEmbedding.objects")
    def test_marks_embeddings_inactive(self, mock_manager):
        mock_filter = MagicMock()
        mock_manager.filter.return_value = mock_filter
        mock_filter.update.return_value = 1

        deactivate_embeddings_for_object("content_nodes", "AAAAAAAAAAAAAAAAAAAAAAAAAAE")

        mock_filter.update.assert_called_once_with(
            is_active=False, is_latest_published=False
        )
