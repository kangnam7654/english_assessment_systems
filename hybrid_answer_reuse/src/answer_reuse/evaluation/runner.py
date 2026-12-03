"""Score every incoming question with each retriever and pick thresholds on dev."""

import hashlib
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from answer_reuse.data.dataset import IncomingQuestion, StoredQuestion
from answer_reuse.evaluation.metrics import (
    Decisions,
    bootstrap_interval,
    evaluate_threshold,
    lowest_threshold_for_precision,
    paired_bootstrap_difference,
    sweep,
    thin_curve,
)
from answer_reuse.search.bm25 import BM25Index
from answer_reuse.search.embedders import Embedder
from answer_reuse.search.hybrid import rrf_scores, weighted_scores
from answer_reuse.search.vector import VectorIndex

ALPHAS = tuple(round(0.1 * i, 1) for i in range(1, 10))
"""Vector weights tried for the weighted hybrid; 0 and 1 are the single retrievers."""


@dataclass(frozen=True)
class EvaluationConfig:
    """Settings recorded with every result file.

    Attributes:
        targets: Reuse-precision targets used to pick alpha and thresholds on
            dev; the first one is the main target shown in charts.
        min_reused: Smallest reuse count a dev threshold may rest on.
        rrf_k: RRF smoothing constant.
        rrf_depth: Documents taken from each ranking for RRF.
        bootstrap_reps: Resamples for test intervals.
        seed: Bootstrap seed.
    """

    targets: tuple[float, ...] = (0.9, 0.95)
    min_reused: int = 5
    rrf_k: int = 60
    rrf_depth: int = 100
    bootstrap_reps: int = 2000
    seed: int = 0


def cached_embeddings(embedder: Embedder, texts: Sequence[str], cache_dir: Path | None) -> np.ndarray:
    """Embed texts, reusing a ``.npy`` file keyed by model name and text hash.

    Args:
        embedder: Model to run.
        texts: Texts in a fixed order.
        cache_dir: Folder for cached arrays, or ``None`` to always recompute.

    Returns:
        Embedding matrix with one row per text.
    """
    if cache_dir is None:
        return embedder.embed(list(texts))
    digest = hashlib.sha256()
    for text in texts:
        digest.update(text.encode())
        digest.update(b"\0")
    slug = embedder.name.replace("/", "__").replace("@", "_")
    path = cache_dir / slug / f"{digest.hexdigest()[:16]}.npy"
    if path.exists():
        return np.load(path)
    matrix = embedder.embed(list(texts))
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, matrix)
    return matrix


def collect_decisions(
    stored: Sequence[StoredQuestion],
    incoming: Sequence[IncomingQuestion],
    embedder: Embedder,
    config: EvaluationConfig,
    *,
    cache_dir: Path | None = None,
) -> tuple[dict[str, Decisions], dict]:
    """Run every retriever variant over all incoming questions.

    Args:
        stored: Answered questions that may be reused.
        incoming: New questions with their correct group, if any.
        embedder: Embedding model for the vector side.
        config: RRF settings.
        cache_dir: Optional folder for cached embeddings.

    Returns:
        Decisions keyed by method name (``bm25``, ``vector``, ``hybrid_rrf`` and
        ``hybrid_weighted@<alpha>`` for each alpha), plus timing information.
    """
    started = time.perf_counter()
    stored_texts = [s.text for s in stored]
    bm25 = BM25Index(stored_texts)
    bm25_seconds = time.perf_counter() - started

    started = time.perf_counter()
    doc_matrix = cached_embeddings(embedder, stored_texts, cache_dir)
    query_matrix = cached_embeddings(embedder, [q.text for q in incoming], cache_dir)
    vector = VectorIndex(stored_texts, embedder, matrix=doc_matrix)
    embed_seconds = time.perf_counter() - started

    groups = [s.group for s in stored]
    methods = ["bm25", "vector", "hybrid_rrf", *(f"hybrid_weighted@{a}" for a in ALPHAS)]
    top = {m: np.zeros(len(incoming), dtype=np.int64) for m in methods}
    score = {m: np.zeros(len(incoming)) for m in methods}
    started = time.perf_counter()
    for row, question in enumerate(incoming):
        lexical = bm25.scores(question.text)
        semantic = vector.scores_from_vector(query_matrix[row])
        variants = {
            "bm25": lexical,
            "vector": semantic,
            "hybrid_rrf": rrf_scores(lexical, semantic, k=config.rrf_k, depth=config.rrf_depth),
            **{f"hybrid_weighted@{a}": weighted_scores(lexical, semantic, a) for a in ALPHAS},
        }
        for name, values in variants.items():
            best = int(np.argmax(values))
            top[name][row] = best
            score[name][row] = values[best]
    search_seconds = time.perf_counter() - started

    answerable = np.asarray([q.has_stored_answer for q in incoming])
    decisions = {
        name: Decisions(
            score=score[name],
            correct=np.asarray([groups[t] == q.group for t, q in zip(top[name], incoming)]),
            answerable=answerable,
        )
        for name in methods
    }
    timing = {
        "bm25_index_seconds": round(bm25_seconds, 2),
        "embedding_seconds_including_cache": round(embed_seconds, 2),
        "scoring_seconds_all_variants": round(search_seconds, 2),
    }
    return decisions, timing


def summarise(
    decisions: dict[str, Decisions], splits: np.ndarray, config: EvaluationConfig
) -> dict:
    """Choose alpha and thresholds on dev for each target, then report the test split.

    For every precision target the weighted hybrid's alpha is the one with the
    fewest dev LLM calls at that target; ties go to the alpha nearest 0.5. Each
    method's threshold is the lowest one that meets the target on dev. The test
    split is used only for reporting.

    Args:
        decisions: Output of ``collect_decisions``.
        splits: ``"dev"``/``"test"`` label per incoming question.
        config: Targets and bootstrap settings.

    Returns:
        JSON-ready dictionary with per-target alpha search, operating points,
        paired differences against the single retrievers, top-1 accuracy on
        answerable questions and test curves.
    """
    dev, test = splits == "dev", splits == "test"

    def threshold(name: str, target: float) -> float | None:
        """Pick the dev threshold for one variant.

        Args:
            name: Variant key in ``decisions``.
            target: Reuse precision to reach.

        Returns:
            Lowest qualifying threshold, or ``None`` if none qualifies.
        """
        return lowest_threshold_for_precision(
            decisions[name].subset(dev), target, min_reused=config.min_reused
        )

    def dev_rate(name: str, target: float) -> float:
        """Measure the dev LLM call rate at the chosen threshold.

        Args:
            name: Variant key in ``decisions``.
            target: Reuse precision to reach.

        Returns:
            Call rate, or 1.0 when no threshold met the target.
        """
        chosen = threshold(name, target)
        if chosen is None:
            return 1.0
        return evaluate_threshold(decisions[name].subset(dev), chosen).llm_call_rate

    report: dict = {
        "alpha_by_target": {},
        "alpha_search_dev_llm_call_rate": {},
        "operating_points": {},
        "paired_differences": {},
        "top1_accuracy_on_answerable": {},
        "test_curves": {},
    }
    for target in config.targets:
        search = {a: dev_rate(f"hybrid_weighted@{a}", target) for a in ALPHAS}
        alpha = min(ALPHAS, key=lambda a: (search[a], abs(a - 0.5)))
        report["alpha_by_target"][str(target)] = alpha
        report["alpha_search_dev_llm_call_rate"][str(target)] = {str(a): r for a, r in search.items()}
        names = {
            "bm25": "bm25",
            "vector": "vector",
            "hybrid_rrf": "hybrid_rrf",
            "hybrid_weighted": f"hybrid_weighted@{alpha}",
        }
        chosen_thresholds = {}
        for label, name in names.items():
            d = decisions[name]
            cut = threshold(name, target)
            chosen_thresholds[label] = cut
            entry: dict = {"target": target, "variant": name, "threshold": cut}
            if cut is not None:
                entry["dev"] = evaluate_threshold(d.subset(dev), cut).to_dict()
                entry["test"] = evaluate_threshold(d.subset(test), cut).to_dict()
                entry["test_bootstrap_95"] = bootstrap_interval(
                    d.subset(test), cut, reps=config.bootstrap_reps, seed=config.seed
                )
            report["operating_points"].setdefault(label, []).append(entry)
        hybrid_cut = chosen_thresholds["hybrid_weighted"]
        for other in ("vector", "bm25"):
            other_cut = chosen_thresholds[other]
            if hybrid_cut is None or other_cut is None:
                continue
            report["paired_differences"].setdefault(str(target), {})[f"hybrid_weighted_minus_{other}"] = (
                paired_bootstrap_difference(
                    decisions[names["hybrid_weighted"]].subset(test),
                    hybrid_cut,
                    decisions[other].subset(test),
                    other_cut,
                    reps=config.bootstrap_reps,
                    seed=config.seed,
                )
            )

    main_alpha = report["alpha_by_target"][str(config.targets[0])]
    for label, name in {
        "bm25": "bm25",
        "vector": "vector",
        "hybrid_rrf": "hybrid_rrf",
        "hybrid_weighted": f"hybrid_weighted@{main_alpha}",
    }.items():
        d = decisions[name]
        report["top1_accuracy_on_answerable"][label] = {
            split: float(d.correct[mask & d.answerable].mean())
            for split, mask in (("dev", dev), ("test", test))
        }
        report["test_curves"][label] = [
            {
                "threshold": p.threshold,
                "llm_call_rate": p.llm_call_rate,
                "reused": p.reused,
                "reuse_precision": p.reuse_precision,
            }
            for p in thin_curve(sweep(d.subset(test)))
        ]
    report["test_curves_hybrid_alpha"] = main_alpha
    return report
