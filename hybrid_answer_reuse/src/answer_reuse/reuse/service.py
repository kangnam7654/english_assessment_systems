"""Answer cache: reuse a stored answer when a similar question was already answered."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from answer_reuse.llm.client import AnswerLLM
from answer_reuse.search.base import Retriever


@dataclass(frozen=True)
class CachedAnswer:
    """A question that already has an answer.

    Attributes:
        question: Question text used for search.
        answer: Stored answer text.
        source_id: Optional identifier of where the pair came from.
    """

    question: str
    answer: str
    source_id: str | None = None


@dataclass(frozen=True)
class Reply:
    """Outcome for one incoming question.

    Attributes:
        answer: Text returned to the user.
        source: ``"cache"`` when a stored answer was reused, ``"llm"`` otherwise.
        score: Retriever confidence for the best stored question, or ``None`` if the cache was empty.
        matched: The stored entry that was considered, or ``None`` if the cache was empty.
    """

    answer: str
    source: Literal["cache", "llm"]
    score: float | None
    matched: CachedAnswer | None


class AnswerReuseService:
    """Search stored questions first and call the LLM only below a threshold.

    The retriever is rebuilt from scratch whenever an LLM answer is added. That
    keeps the code short and is fine for the demo; a large live cache would need
    an index that accepts inserts.

    Attributes:
        threshold: Minimum retriever score for reuse.
        entries: Stored question and answer pairs, in index order.
        llm: Client used when no stored answer is close enough.
        remember: Whether new LLM answers are added to the cache.
    """

    def __init__(
        self,
        entries: Sequence[CachedAnswer],
        build_retriever: Callable[[list[str]], Retriever],
        llm: AnswerLLM,
        *,
        threshold: float,
        remember: bool = True,
    ):
        """Index the initial entries.

        Args:
            entries: Initial stored pairs; may be empty.
            build_retriever: Builds a retriever over a list of question texts.
            llm: Client used for questions the cache cannot answer.
            threshold: Minimum score for reuse, on the retriever's own scale.
            remember: Add each new LLM answer to the cache.
        """
        self.entries = list(entries)
        self._build = build_retriever
        self.llm = llm
        self.threshold = threshold
        self.remember = remember
        self._retriever = self._build([e.question for e in self.entries]) if self.entries else None

    def ask(self, question: str) -> Reply:
        """Answer one question.

        Args:
            question: Incoming question text.

        Returns:
            The reused or newly generated answer with its decision details.
        """
        matched = None
        score = None
        if self._retriever is not None:
            match = self._retriever.best(question)
            matched = self.entries[match.index]
            score = match.score
            if score >= self.threshold:
                return Reply(answer=matched.answer, source="cache", score=score, matched=matched)
        answer = self.llm.answer(question)
        if self.remember:
            self.entries.append(CachedAnswer(question=question, answer=answer))
            self._retriever = self._build([e.question for e in self.entries])
        return Reply(answer=answer, source="llm", score=score, matched=matched)
