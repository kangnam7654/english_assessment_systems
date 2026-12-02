"""Answer a short stream of learner questions, reusing stored answers when one is close enough.

The stored questions and answers below were written for this repository. They
show the decision flow only; the measured results come from ``answer-reuse-evaluate``.
"""

import argparse

from answer_reuse.llm import LLMSettings, MockLLM, OpenAICompatibleLLM
from answer_reuse.reuse import AnswerReuseService, CachedAnswer
from answer_reuse.search import BM25Index, VectorIndex, WeightedHybrid
from answer_reuse.search.embedders import (
    DEFAULT_MODEL,
    DEFAULT_REVISION,
    HashingEmbedder,
)

SEED = [
    CachedAnswer(
        "Do I say 'since 2019' or 'for 2019' with the present perfect?",
        "Use 'since' with a starting point (since 2019) and 'for' with a length of time (for five years).",
    ),
    CachedAnswer(
        "Is it 'a hour' or 'an hour'?",
        "'An hour'. The h is silent, so the word starts with a vowel sound.",
    ),
    CachedAnswer(
        "What is the difference between 'make' and 'do'?",
        "'Make' usually means creating something (make a cake); 'do' is for tasks and activities (do homework).",
    ),
    CachedAnswer(
        "When should I use 'in', 'on' and 'at' for time?",
        "'At' for clock times, 'on' for days and dates, 'in' for months, years and longer periods.",
    ),
    CachedAnswer(
        "What does the idiom 'break the ice' mean?",
        "To say or do something that makes people feel relaxed when they first meet.",
    ),
]

STREAM = [
    "Should I write 'a hour' or 'an hour'?",
    "present perfect: 'since' or 'for' before a year?",
    "How do I pronounce the word 'colonel'?",
    "What's the meaning of 'break the ice'?",
    "how is 'colonel' pronounced",
    "Is 'irregardless' a real word?",
]


def main(argv: list[str] | None = None) -> int:
    """Run the demo stream and print each decision.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--llm", choices=["mock", "openai"], default="mock",
                        help="'openai' reads ANSWER_REUSE_LLM_* environment variables.")
    parser.add_argument("--embedder", choices=["sentence-transformers", "hashing"], default="sentence-transformers",
                        help="'hashing' needs no download but only measures word overlap.")
    parser.add_argument("--alpha", type=float, default=0.5, help="Vector weight in the hybrid score.")
    parser.add_argument("--threshold", type=float, default=0.4, help="Minimum hybrid score for reuse.")
    args = parser.parse_args(argv)

    if args.embedder == "hashing":
        embedder = HashingEmbedder()
    else:
        from answer_reuse.search.embedders import SentenceTransformerEmbedder

        embedder = SentenceTransformerEmbedder(DEFAULT_MODEL, revision=DEFAULT_REVISION)
    llm = MockLLM() if args.llm == "mock" else OpenAICompatibleLLM(LLMSettings.from_env())

    def build(texts: list[str]) -> WeightedHybrid:
        """Index the stored questions for the hybrid retriever.

        Args:
            texts: Stored question texts.

        Returns:
            Weighted hybrid retriever over ``texts``.
        """
        return WeightedHybrid(BM25Index(texts), VectorIndex(texts, embedder), alpha=args.alpha)

    service = AnswerReuseService(SEED, build, llm, threshold=args.threshold)
    print(f"embedder={embedder.name} llm={args.llm} alpha={args.alpha} threshold={args.threshold}\n")
    for question in STREAM:
        reply = service.ask(question)
        matched = reply.matched.question if reply.matched else "-"
        score = f"{reply.score:.3f}" if reply.score is not None else "-"
        print(f"[{reply.source:5}] score={score}  {question}")
        print(f"        closest stored: {matched}")
        print(f"        answer: {reply.answer[:100]}\n")
    print(f"LLM calls: {llm.calls} of {len(STREAM)} questions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
