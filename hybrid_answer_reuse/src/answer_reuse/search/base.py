"""Common retriever contract used by the reuse service and the evaluation."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class Match:
    """Best stored question for one incoming question.

    Attributes:
        index: Position of the stored question in the indexed list.
        score: Confidence used for the reuse decision. Higher means more similar;
            the scale depends on the retriever.
    """

    index: int
    score: float


class Retriever(Protocol):
    """Anything that can score all stored questions for a query."""

    name: str

    def scores(self, query: str) -> np.ndarray:
        """Score every stored question.

        Args:
            query: Incoming question text.

        Returns:
            Float array with one confidence per stored question.
        """
        ...

    def best(self, query: str) -> Match:
        """Return the highest-scoring stored question.

        Args:
            query: Incoming question text.

        Returns:
            Index and confidence of the best stored question.
        """
        ...


def best_of(scores: np.ndarray) -> Match:
    """Pick the top entry of a score array, breaking ties by the lowest index.

    Args:
        scores: One score per stored question; must be non-empty.

    Returns:
        Index and score of the best entry.

    Raises:
        ValueError: The array is empty.
    """
    if scores.size == 0:
        raise ValueError("Cannot pick a match from an empty index.")
    index = int(np.argmax(scores))
    return Match(index=index, score=float(scores[index]))
