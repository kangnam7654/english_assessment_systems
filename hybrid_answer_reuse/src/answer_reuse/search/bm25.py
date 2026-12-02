"""Okapi BM25 over an inverted index, with a query-relative score scale."""

import math
from collections import Counter
from collections.abc import Sequence

import numpy as np

from answer_reuse.search.base import Match, best_of
from answer_reuse.text import tokenize


class BM25Index:
    """Score stored questions against a query with Okapi BM25.

    Raw BM25 grows with query length, so a single reuse threshold would mean
    different things for short and long questions. ``scores`` therefore divides
    by an upper bound that depends only on the query: the sum over its distinct
    terms of ``idf * (k1 + 1)``, the limit of one term's contribution as term
    frequency grows. Query terms missing from the index count with the IDF of a
    term seen in no document, so unseen words lower the score. Results fall in
    ``[0, 1)``.

    Attributes:
        name: Label used in reports.
        k1: Term-frequency saturation.
        b: Document-length normalisation strength.
    """

    name = "bm25"

    def __init__(self, documents: Sequence[str], *, k1: float = 1.2, b: float = 0.75):
        """Build postings for every document.

        Args:
            documents: Texts of the stored questions.
            k1: Term-frequency saturation parameter.
            b: Length normalisation parameter between 0 and 1.

        Raises:
            ValueError: Parameters are outside their valid range.
        """
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("BM25 needs k1 > 0 and 0 <= b <= 1.")
        self.k1 = k1
        self.b = b
        self.size = len(documents)
        lengths = np.zeros(self.size, dtype=np.float64)
        postings: dict[str, tuple[list[int], list[int]]] = {}
        for doc_id, text in enumerate(documents):
            counts = Counter(tokenize(text))
            lengths[doc_id] = sum(counts.values())
            for term, freq in counts.items():
                ids, tfs = postings.setdefault(term, ([], []))
                ids.append(doc_id)
                tfs.append(freq)
        average = float(lengths.mean()) if self.size and lengths.mean() > 0 else 1.0
        self._length_norm = k1 * (1 - b + b * lengths / average)
        self._postings = {
            term: (np.asarray(ids, dtype=np.int64), np.asarray(tfs, dtype=np.float64))
            for term, (ids, tfs) in postings.items()
        }

    def idf(self, term: str) -> float:
        """Return the non-negative BM25 IDF of a term.

        Args:
            term: Token as produced by ``tokenize``.

        Returns:
            ``log(1 + (N - df + 0.5) / (df + 0.5))``; unseen terms use ``df = 0``.
        """
        posting = self._postings.get(term)
        df = 0 if posting is None else len(posting[0])
        return math.log(1 + (self.size - df + 0.5) / (df + 0.5))

    def raw_scores(self, query: str) -> np.ndarray:
        """Compute plain BM25 for every document.

        Args:
            query: Incoming question text.

        Returns:
            Array of BM25 scores, zero where no query term matches.
        """
        scores = np.zeros(self.size, dtype=np.float64)
        for term in set(tokenize(query)):
            posting = self._postings.get(term)
            if posting is None:
                continue
            ids, tfs = posting
            scores[ids] += self.idf(term) * tfs * (self.k1 + 1) / (tfs + self._length_norm[ids])
        return scores

    def upper_bound(self, query: str) -> float:
        """Return the query-only ceiling used to scale scores.

        Args:
            query: Incoming question text.

        Returns:
            ``sum(idf(t) * (k1 + 1))`` over distinct query terms; 0 for an empty query.
        """
        return sum(self.idf(term) for term in set(tokenize(query))) * (self.k1 + 1)

    def scores(self, query: str) -> np.ndarray:
        """Compute BM25 scaled into ``[0, 1)`` by the query's upper bound.

        Args:
            query: Incoming question text.

        Returns:
            Scaled scores; all zeros if the query has no tokens.
        """
        ceiling = self.upper_bound(query)
        if ceiling == 0:
            return np.zeros(self.size, dtype=np.float64)
        return self.raw_scores(query) / ceiling

    def best(self, query: str) -> Match:
        """Return the best stored question by scaled BM25.

        Args:
            query: Incoming question text.

        Returns:
            Index and scaled score of the best document.
        """
        return best_of(self.scores(query))
