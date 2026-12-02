"""Threshold sweep and operating-point selection."""

import numpy as np

from answer_reuse.evaluation.metrics import (
    Decisions,
    bootstrap_interval,
    evaluate_threshold,
    lowest_threshold_for_precision,
    paired_bootstrap_difference,
    sweep,
    thin_curve,
)

# Six incoming questions: four with a correct stored answer (three retrieved correctly), two without.
DECISIONS = Decisions(
    score=np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4]),
    correct=np.array([True, True, False, False, True, False]),
    answerable=np.array([True, True, False, True, True, False]),
)


def test_evaluate_threshold_counts():
    """Reuse at >= 0.7 covers three questions, two of them correct."""
    point = evaluate_threshold(DECISIONS, 0.7)
    assert point.reused == 3
    assert point.llm_calls == 3
    assert point.llm_call_rate == 0.5
    assert point.reuse_precision == 2 / 3
    assert point.answerable_reused_correctly == 2 / 4
    assert point.unanswerable_reused == 1 / 2


def test_lowest_threshold_meeting_precision():
    """Precision 1.0 holds down to 0.8; precision 0.6 holds down to 0.5."""
    assert lowest_threshold_for_precision(DECISIONS, 1.0, min_reused=1) == 0.8
    assert lowest_threshold_for_precision(DECISIONS, 0.6, min_reused=1) == 0.5
    assert lowest_threshold_for_precision(DECISIONS, 1.0, min_reused=3) is None


def test_bootstrap_is_reproducible():
    """The same seed gives the same interval."""
    first = bootstrap_interval(DECISIONS, 0.7, reps=200, seed=1)
    assert first == bootstrap_interval(DECISIONS, 0.7, reps=200, seed=1)
    low, high = first["llm_call_rate"]
    assert 0 <= low <= 0.5 <= high <= 1


def test_paired_difference_of_identical_methods_is_zero():
    """A method compared with itself differs by exactly zero in every resample."""
    diff = paired_bootstrap_difference(DECISIONS, 0.7, DECISIONS, 0.7, reps=100)
    assert diff["llm_call_rate"] == 0
    assert diff["llm_call_rate_95"] == [0.0, 0.0]


def test_paired_difference_sign():
    """A lower threshold reuses more, so it makes fewer LLM calls."""
    diff = paired_bootstrap_difference(DECISIONS, 0.5, DECISIONS, 0.8, reps=100)
    assert diff["llm_call_rate"] == (1 / 6) - (4 / 6)


def test_thin_curve_keeps_ends_and_spacing():
    """Thinning keeps both ends and spaces kept points by at least one step."""
    rng = np.random.default_rng(1)
    decisions = Decisions(
        score=rng.random(500),
        correct=rng.random(500) > 0.3,
        answerable=np.ones(500, dtype=bool),
    )
    full = sweep(decisions)
    thin = thin_curve(full, step=0.05)
    assert thin[0] == full[0] and thin[-1] == full[-1]
    assert len(thin) < 30
    rates = [p.llm_call_rate for p in thin[:-1]]
    assert all(a - b >= 0.05 for a, b in zip(rates, rates[1:]))
