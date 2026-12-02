"""Text cleanup and BM25 scoring."""

import numpy as np
import pytest

from answer_reuse.search.bm25 import BM25Index
from answer_reuse.text import html_to_text, tokenize

DOCS = [
    "Difference between since and for with the present perfect",
    "When do I use a or an before a word starting with h",
    "Is it correct to say I am agree with you",
]


def test_html_to_text_drops_tags_and_urls():
    """Tags become spaces and links disappear so a linked question id cannot leak."""
    markup = "<p>See <a href='https://ell.stackexchange.com/q/1'>this</a>.</p><p>Second https://x.y/z line</p>"
    assert html_to_text(markup) == "See this. Second line"


def test_tokenize_keeps_function_words_and_contractions():
    """Articles and contractions survive because learners ask about them."""
    assert tokenize("Don't use THE article here, use a.") == ["don't", "use", "the", "article", "here", "use", "a"]


def test_bm25_ranks_matching_document_first():
    """The document sharing the most rare words wins."""
    index = BM25Index(DOCS)
    assert index.best("present perfect: since or for?").index == 0
    assert index.best("a or an before h").index == 1


def test_bm25_scaled_scores_stay_below_one():
    """Scores are divided by a query-only upper bound."""
    index = BM25Index(DOCS)
    scores = index.scores(DOCS[2])
    assert scores.max() < 1
    assert scores.min() >= 0


def test_unseen_query_words_lower_the_score():
    """Words absent from every stored question count against the match."""
    index = BM25Index(DOCS)
    plain = index.scores("present perfect since for")[0]
    extra = index.scores("present perfect since for quantum chromodynamics")[0]
    assert extra < plain


def test_empty_query_scores_zero():
    """A query without tokens matches nothing."""
    assert not BM25Index(DOCS).scores("?!").any()


@pytest.mark.parametrize("k1,b", [(0, 0.5), (1.2, 1.5)])
def test_bm25_rejects_bad_parameters(k1, b):
    """Invalid k1 or b raises."""
    with pytest.raises(ValueError):
        BM25Index(DOCS, k1=k1, b=b)


def test_raw_scores_match_hand_computation():
    """One-term query on a two-document corpus matches the formula."""
    index = BM25Index(["cat cat dog", "dog"], k1=1.2, b=0.75)
    idf = np.log(1 + (2 - 1 + 0.5) / (1 + 0.5))
    norm = 1.2 * (1 - 0.75 + 0.75 * 3 / 2)
    assert index.raw_scores("cat")[0] == pytest.approx(idf * 2 * 2.2 / (2 + norm))
    assert index.raw_scores("cat")[1] == 0
