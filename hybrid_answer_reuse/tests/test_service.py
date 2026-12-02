"""Answer reuse decisions with the Mock LLM."""

from answer_reuse.llm import MockLLM
from answer_reuse.reuse import AnswerReuseService, CachedAnswer
from answer_reuse.search import BM25Index

FAQ = [
    CachedAnswer("Should I say 'on the weekend' or 'at the weekend'?", "Both; US English prefers 'on'."),
    CachedAnswer("What is the past tense of 'lead'?", "'Led', pronounced like the colour 'red'."),
]


def service(threshold: float, *, remember: bool = True) -> AnswerReuseService:
    """Build a BM25-backed service over the FAQ.

    Args:
        threshold: Reuse threshold on the scaled BM25 scale.
        remember: Whether LLM answers are added to the cache.

    Returns:
        Service with a fresh Mock LLM.
    """
    return AnswerReuseService(FAQ, BM25Index, MockLLM(), threshold=threshold, remember=remember)


def test_close_question_reuses_stored_answer():
    """A near-copy of a stored question gets the stored answer and no LLM call."""
    svc = service(0.2)
    reply = svc.ask("past tense of lead?")
    assert reply.source == "cache"
    assert reply.answer == FAQ[1].answer
    assert svc.llm.calls == 0


def test_unrelated_question_calls_llm_and_is_remembered():
    """A new question goes to the LLM once, then its paraphrase is reused."""
    svc = service(0.2)
    first = svc.ask("How do I pronounce 'colonel'?")
    second = svc.ask("how to pronounce colonel")
    assert first.source == "llm"
    assert second.source == "cache"
    assert second.answer == first.answer
    assert svc.llm.calls == 1


def test_threshold_above_any_score_always_calls_llm():
    """With an unreachable threshold every question costs one call."""
    svc = service(1.0, remember=False)
    for question in ("past tense of lead?", "on the weekend or at the weekend"):
        assert svc.ask(question).source == "llm"
    assert svc.llm.calls == 2


def test_empty_cache_calls_llm():
    """Without stored answers the first question must go to the LLM."""
    svc = AnswerReuseService([], BM25Index, MockLLM(), threshold=0.1)
    reply = svc.ask("Is 'irregardless' a word?")
    assert reply.source == "llm" and reply.matched is None
