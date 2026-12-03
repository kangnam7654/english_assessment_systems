"""Cosine similarity over sentence embeddings."""

from collections.abc import Sequence

import numpy as np

from answer_reuse.search.base import Match, best_of
from answer_reuse.search.embedders import Embedder


class VectorIndex:
    """Score stored questions by cosine similarity of their embeddings.

    Attributes:
        name: Label used in reports.
        embedder: Model that turns texts into vectors.
        matrix: L2-normalised document embeddings, one row per stored question.
    """

    name = "vector"

    def __init__(
        self,
        documents: Sequence[str],
        embedder: Embedder,
        *,
        matrix: np.ndarray | None = None,
    ):
        """Embed the documents, or reuse a precomputed matrix.

        Args:
            documents: Texts of the stored questions.
            embedder: Model used for documents and later queries.
            matrix: Optional cached embeddings with one row per document.

        Raises:
            ValueError: A supplied matrix does not match the document count.
        """
        self.embedder = embedder
        if matrix is None:
            matrix = embedder.embed(list(documents))
        if matrix.shape[0] != len(documents):
            raise ValueError("Embedding matrix rows must match the number of documents.")
        self.matrix = _normalise(np.asarray(matrix, dtype=np.float32))

    def scores(self, query: str) -> np.ndarray:
        """Compute cosine similarity between the query and every document.

        Args:
            query: Incoming question text.

        Returns:
            Similarities in ``[-1, 1]``.
        """
        vector = _normalise(self.embedder.embed([query]))[0]
        return (self.matrix @ vector).astype(np.float64)

    def scores_from_vector(self, vector: np.ndarray) -> np.ndarray:
        """Compute cosine similarity for a query that was already embedded.

        Args:
            vector: Query embedding of the same dimension as the index.

        Returns:
            Similarities in ``[-1, 1]``.
        """
        unit = _normalise(np.asarray(vector, dtype=np.float32)[None, :])[0]
        return (self.matrix @ unit).astype(np.float64)

    def best(self, query: str) -> Match:
        """Return the stored question with the highest cosine similarity.

        Args:
            query: Incoming question text.

        Returns:
            Index and cosine similarity of the best document.
        """
        return best_of(self.scores(query))


def _normalise(matrix: np.ndarray) -> np.ndarray:
    """Scale rows to unit length, leaving all-zero rows unchanged.

    Args:
        matrix: Two-dimensional array of embeddings.

    Returns:
        Row-normalised copy.
    """
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms
