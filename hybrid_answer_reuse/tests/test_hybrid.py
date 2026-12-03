"""Vector index and the two hybrid combinations."""

import numpy as np
import pytest

from answer_reuse.search import BM25Index, RRFHybrid, VectorIndex, WeightedHybrid
from answer_reuse.search.embedders import HashingEmbedder
from answer_reuse.search.hybrid import rrf_scores, weighted_scores

DOCS = [
    "How do I use the present perfect with since",
    "Which preposition goes with arrive: in or at",
    "Meaning of the idiom break the ice",
]


def test_weighted_extremes_equal_single_retrievers():
    """Alpha 0 is BM25 alone and alpha 1 is vector alone."""
    bm25 = np.array([0.1, 0.4])
    vector = np.array([0.9, 0.2])
    assert np.allclose(weighted_scores(bm25, vector, 0.0), bm25)
    assert np.allclose(weighted_scores(bm25, vector, 1.0), vector)
    with pytest.raises(ValueError):
        weighted_scores(bm25, vector, 1.5)


def test_rrf_scales_agreement_to_one():
    """A document ranked first by both lists scores exactly 1."""
    fused = rrf_scores(np.array([0.9, 0.5, 0.0]), np.array([0.8, 0.1, 0.7]), k=60, depth=10)
    assert fused[0] == pytest.approx(1.0)
    assert fused[1] < fused[0]


def test_rrf_ignores_documents_without_shared_words():
    """BM25 zero scores give no BM25 rank contribution."""
    fused = rrf_scores(np.array([0.0, 0.0]), np.array([0.5, 0.4]), k=60, depth=10)
    assert fused[0] == pytest.approx((1 / 61) / (2 / 61))


def test_vector_index_finds_overlapping_text():
    """The hashing embedder is enough to find a near-copy."""
    index = VectorIndex(DOCS, HashingEmbedder())
    assert index.best("which preposition goes with arrive").index == 1


def test_hybrids_agree_on_clear_match():
    """Both hybrids pick the obvious duplicate."""
    bm25 = BM25Index(DOCS)
    vector = VectorIndex(DOCS, HashingEmbedder())
    query = "what does break the ice mean"
    assert WeightedHybrid(bm25, vector, alpha=0.5).best(query).index == 2
    assert RRFHybrid(bm25, vector).best(query).index == 2


def test_hybrid_rejects_mismatched_indexes():
    """Indexes over different question lists cannot be combined."""
    with pytest.raises(ValueError):
        WeightedHybrid(BM25Index(DOCS), VectorIndex(DOCS[:2], HashingEmbedder()))
