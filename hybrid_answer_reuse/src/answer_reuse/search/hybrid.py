"""Two ways to combine BM25 and vector scores: weighted sum and reciprocal rank fusion."""

import numpy as np

from answer_reuse.search.base import Match, best_of
from answer_reuse.search.bm25 import BM25Index
from answer_reuse.search.vector import VectorIndex


def weighted_scores(bm25: np.ndarray, vector: np.ndarray, alpha: float) -> np.ndarray:
    """Blend scaled BM25 and cosine similarity linearly.

    Args:
        bm25: Scaled BM25 scores in ``[0, 1)``.
        vector: Cosine similarities.
        alpha: Weight of the vector score between 0 and 1.

    Returns:
        ``alpha * vector + (1 - alpha) * bm25``.

    Raises:
        ValueError: ``alpha`` is outside ``[0, 1]``.
    """
    if not 0 <= alpha <= 1:
        raise ValueError("alpha must be between 0 and 1.")
    return alpha * vector + (1 - alpha) * bm25


def rrf_scores(bm25: np.ndarray, vector: np.ndarray, *, k: int = 60, depth: int = 100) -> np.ndarray:
    """Fuse two rankings with reciprocal rank fusion, scaled to ``[0, 1]``.

    Each list contributes ``1 / (k + rank)`` for its top ``depth`` documents
    (rank starts at 1). BM25 documents with a score of zero share no word with
    the query and contribute nothing. The sum is divided by ``2 / (k + 1)``, the
    value for a document ranked first by both, so 1.0 means "both agree on it".

    Args:
        bm25: Scores from the BM25 index.
        vector: Scores from the vector index.
        k: RRF smoothing constant.
        depth: How many top documents of each list take part.

    Returns:
        Fused confidence per document.
    """
    fused = np.zeros_like(bm25, dtype=np.float64)
    for scores, positive_only in ((bm25, True), (vector, False)):
        n = min(depth, scores.size)
        top = np.argpartition(-scores, n - 1)[:n] if n < scores.size else np.arange(scores.size)
        top = top[np.lexsort((top, -scores[top]))]
        if positive_only:
            top = top[scores[top] > 0]
        fused[top] += 1.0 / (k + np.arange(1, top.size + 1))
    return fused / (2.0 / (k + 1))


class WeightedHybrid:
    """Retriever that blends scaled BM25 and cosine similarity.

    Attributes:
        name: Label used in reports.
        bm25: Keyword index over the stored questions.
        vector: Embedding index over the same questions in the same order.
        alpha: Weight of the vector score.
    """

    name = "hybrid_weighted"

    def __init__(self, bm25: BM25Index, vector: VectorIndex, *, alpha: float = 0.5):
        """Pair two indexes built over the same questions.

        Args:
            bm25: Keyword index.
            vector: Embedding index.
            alpha: Weight of the vector score between 0 and 1.

        Raises:
            ValueError: The indexes have different sizes or alpha is invalid.
        """
        if bm25.size != vector.matrix.shape[0]:
            raise ValueError("BM25 and vector indexes must cover the same questions.")
        weighted_scores(np.zeros(1), np.zeros(1), alpha)
        self.bm25 = bm25
        self.vector = vector
        self.alpha = alpha

    def scores(self, query: str) -> np.ndarray:
        """Score every stored question with the weighted blend.

        Args:
            query: Incoming question text.

        Returns:
            Blended scores.
        """
        return weighted_scores(self.bm25.scores(query), self.vector.scores(query), self.alpha)

    def best(self, query: str) -> Match:
        """Return the best stored question by the weighted blend.

        Args:
            query: Incoming question text.

        Returns:
            Index and blended score.
        """
        return best_of(self.scores(query))


class RRFHybrid:
    """Retriever that fuses the BM25 and vector rankings with RRF.

    Attributes:
        name: Label used in reports.
        bm25: Keyword index over the stored questions.
        vector: Embedding index over the same questions in the same order.
        k: RRF smoothing constant.
        depth: Number of top documents taken from each ranking.
    """

    name = "hybrid_rrf"

    def __init__(self, bm25: BM25Index, vector: VectorIndex, *, k: int = 60, depth: int = 100):
        """Pair two indexes built over the same questions.

        Args:
            bm25: Keyword index.
            vector: Embedding index.
            k: RRF smoothing constant.
            depth: Number of top documents taken from each ranking.

        Raises:
            ValueError: The indexes have different sizes.
        """
        if bm25.size != vector.matrix.shape[0]:
            raise ValueError("BM25 and vector indexes must cover the same questions.")
        self.bm25 = bm25
        self.vector = vector
        self.k = k
        self.depth = depth

    def scores(self, query: str) -> np.ndarray:
        """Score every stored question with scaled RRF.

        Args:
            query: Incoming question text.

        Returns:
            Fused confidence in ``[0, 1]``.
        """
        return rrf_scores(
            self.bm25.scores(query), self.vector.scores(query), k=self.k, depth=self.depth
        )

    def best(self, query: str) -> Match:
        """Return the best stored question by RRF.

        Args:
            query: Incoming question text.

        Returns:
            Index and fused confidence.
        """
        return best_of(self.scores(query))
