import pytest

from search import utils


def test_normalize_arabic_removes_diacritics_and_normalizes_letters():
    text = "إِحصَاءاتُ وآثارُ الألف ى؟"

    normalized = utils.normalize_arabic(text)

    assert normalized == "احصاءات واثار الالف ي"


def test_build_language_queries_applies_language_specific_prefix_rules():
    query_en, query_ar, raw_query_en, raw_query_ar = utils.build_language_queries(
        "اقتصاد data",
    )

    assert query_en == "اقتصاد data"
    assert query_ar == "اقتصاد data"
    assert raw_query_en == "اقتصاد:* & data:*"
    assert raw_query_ar == "اقتصاد:* & data:*"


def test_build_language_queries_uses_short_prefix_for_arabic_terms():
    _, _, raw_query_en, raw_query_ar = utils.build_language_queries("من data")

    # English prefix is >= 4 chars; Arabic prefix is >= 2 chars.
    assert raw_query_en == "من & data:*"
    assert raw_query_ar == "من:* & data:*"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Hello", False),
        ("مرحبا", True),
        ("abc123 الاقتصاد", True),
    ],
)
def test_contains_arabic(query, expected):
    assert utils.contains_arabic(query) is expected
