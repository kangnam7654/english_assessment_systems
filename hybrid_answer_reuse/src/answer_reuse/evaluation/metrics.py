"""Threshold sweeps, operating-point selection and bootstrap intervals."""

from dataclasses import asdict, dataclass

import numpy as np


@dataclass(frozen=True)
class Decisions:
    """Top-1 outcome of one retriever over a set of incoming questions.

    Attributes:
        score: Confidence of the best stored question, one per incoming question.
        correct: Whether reusing that stored question's answer is correct.
        answerable: Whether any stored answer is correct for the incoming question.
    """

    score: np.ndarray
    correct: np.ndarray
    answerable: np.ndarray

    def subset(self, mask: np.ndarray) -> "Decisions":
        """Select rows.

        Args:
            mask: Boolean mask or integer index array.

        Returns:
            Decisions for the selected incoming questions.
        """
        return Decisions(self.score[mask], self.correct[mask], self.answerable[mask])


@dataclass(frozen=True)
class OperatingPoint:
    """What happens at one reuse threshold.

    Attributes:
        threshold: Minimum score for reuse.
        questions: Number of incoming questions.
        llm_calls: Questions sent to the LLM.
        llm_call_rate: ``llm_calls / questions``.
        reused: Questions answered from the cache.
        reuse_precision: Share of reused answers that are correct; ``None`` when
            nothing was reused.
        answerable_reused_correctly: Share of questions with a correct stored
            answer that received it.
        unanswerable_reused: Share of questions without a correct stored answer
            that wrongly received one.
    """

    threshold: float
    questions: int
    llm_calls: int
    llm_call_rate: float
    reused: int
    reuse_precision: float | None
    answerable_reused_correctly: float
    unanswerable_reused: float

    def to_dict(self) -> dict:
        """Convert to plain JSON types.

        Returns:
            Dictionary of the fields.
        """
        return asdict(self)


def evaluate_threshold(decisions: Decisions, threshold: float) -> OperatingPoint:
    """Apply one threshold.

    Args:
        decisions: Top-1 outcomes.
        threshold: Minimum score for reuse.

    Returns:
        Counts and rates at that threshold.
    """
    reuse = decisions.score >= threshold
    n = int(decisions.score.size)
    reused = int(reuse.sum())
    right = int((reuse & decisions.correct).sum())
    known = decisions.answerable
    n_known = int(known.sum())
    n_new = n - n_known
    return OperatingPoint(
        threshold=float(threshold),
        questions=n,
        llm_calls=n - reused,
        llm_call_rate=(n - reused) / n if n else 0.0,
        reused=reused,
        reuse_precision=right / reused if reused else None,
        answerable_reused_correctly=int((reuse & decisions.correct & known).sum()) / n_known if n_known else 0.0,
        unanswerable_reused=int((reuse & ~known).sum()) / n_new if n_new else 0.0,
    )


def sweep(decisions: Decisions) -> list[OperatingPoint]:
    """Evaluate every distinct score as a threshold, highest first.

    Args:
        decisions: Top-1 outcomes.

    Returns:
        Operating points from fewest to most reuses.
    """
    return [evaluate_threshold(decisions, t) for t in np.unique(decisions.score)[::-1]]


def thin_curve(points: list[OperatingPoint], *, step: float = 0.005) -> list[OperatingPoint]:
    """Keep one operating point per ``step`` of LLM call rate.

    A full sweep has one point per distinct score, which is thousands of points
    for a few thousand questions. Charts only need the shape.

    Args:
        points: Output of :func:`sweep`, ordered from fewest to most reuses.
        step: Minimum drop in call rate between two kept points.

    Returns:
        Subset of ``points`` that always contains the first and last point.
    """
    if not points:
        return []
    kept = [points[0]]
    for point in points[1:-1]:
        if kept[-1].llm_call_rate - point.llm_call_rate >= step:
            kept.append(point)
    if len(points) > 1:
        kept.append(points[-1])
    return kept


def lowest_threshold_for_precision(
    decisions: Decisions, target: float, *, min_reused: int = 5
) -> float | None:
    """Find the lowest threshold whose reuse precision meets a target.

    The lowest such threshold reuses the most answers, so it gives the fewest LLM
    calls that still meet the quality target on this data.

    Args:
        decisions: Top-1 outcomes, normally from the dev split.
        target: Required reuse precision between 0 and 1.
        min_reused: Ignore thresholds that reuse fewer answers than this, so a
            handful of lucky matches cannot set the threshold.

    Returns:
        The threshold, or ``None`` if no threshold meets the target.
    """
    best = None
    for point in sweep(decisions):
        if point.reused >= min_reused and point.reuse_precision is not None and point.reuse_precision >= target:
            best = point.threshold
    return best


def bootstrap_interval(
    decisions: Decisions, threshold: float, *, reps: int = 2000, seed: int = 0
) -> dict[str, list[float]]:
    """Percentile bootstrap over incoming questions at a fixed threshold.

    Args:
        decisions: Top-1 outcomes, normally from the test split.
        threshold: Threshold chosen elsewhere.
        reps: Number of resamples.
        seed: Random seed.

    Returns:
        2.5th and 97.5th percentiles of LLM call rate and reuse precision.
    """
    rng = np.random.default_rng(seed)
    n = decisions.score.size
    rates, precisions = [], []
    for _ in range(reps):
        point = evaluate_threshold(decisions.subset(rng.integers(0, n, n)), threshold)
        rates.append(point.llm_call_rate)
        if point.reuse_precision is not None:
            precisions.append(point.reuse_precision)
    return {"llm_call_rate": _interval(rates), "reuse_precision": _interval(precisions)}


def _interval(values: list[float]) -> list[float]:
    """Return the central 95% range of bootstrap values.

    Args:
        values: One statistic per resample.

    Returns:
        ``[2.5th percentile, 97.5th percentile]``, or an empty list.
    """
    if not values:
        return []
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]


def paired_bootstrap_difference(
    first: Decisions,
    first_threshold: float,
    second: Decisions,
    second_threshold: float,
    *,
    reps: int = 2000,
    seed: int = 0,
) -> dict[str, float | list[float]]:
    """Bootstrap the difference between two methods on the same incoming questions.

    Both methods are evaluated on the same resampled rows each time, so the
    interval reflects the paired difference rather than two separate spreads.

    Args:
        first: Decisions of the first method.
        first_threshold: Threshold of the first method.
        second: Decisions of the second method over the same questions.
        second_threshold: Threshold of the second method.
        reps: Number of resamples.
        seed: Random seed.

    Returns:
        Point difference (first minus second) and 95% percentile interval for
        LLM call rate and reuse precision.
    """
    rng = np.random.default_rng(seed)
    n = first.score.size

    def diff(rows: np.ndarray | slice) -> tuple[float, float | None]:
        """Compare both methods on the same rows.

        Args:
            rows: Row indices of one resample, or a slice for the full set.

        Returns:
            Call-rate difference and reuse-precision difference (``None`` when
            either method reused nothing).
        """
        a = evaluate_threshold(first.subset(rows), first_threshold)
        b = evaluate_threshold(second.subset(rows), second_threshold)
        precision = (
            None
            if a.reuse_precision is None or b.reuse_precision is None
            else a.reuse_precision - b.reuse_precision
        )
        return a.llm_call_rate - b.llm_call_rate, precision

    point_rate, point_precision = diff(slice(None))
    rates, precisions = [], []
    for _ in range(reps):
        rate, precision = diff(rng.integers(0, n, n))
        rates.append(rate)
        if precision is not None:
            precisions.append(precision)
    return {
        "llm_call_rate": point_rate,
        "llm_call_rate_95": [float(np.percentile(rates, 2.5)), float(np.percentile(rates, 97.5))],
        "reuse_precision": point_precision,
        "reuse_precision_95": [float(np.percentile(precisions, 2.5)), float(np.percentile(precisions, 97.5))]
        if precisions
        else [],
    }
