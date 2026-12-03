"""Building the evaluation set from a miniature dump written in the test."""

from pathlib import Path
from xml.sax.saxutils import quoteattr

import numpy as np

from answer_reuse.data.dataset import load_incoming, load_stored, write_jsonl
from answer_reuse.data.stackexchange import StackExchangeConfig, build_dataset
from answer_reuse.evaluation.runner import (
    EvaluationConfig,
    collect_decisions,
    summarise,
)
from answer_reuse.search.embedders import HashingEmbedder

# (id, type, created, title, body, parent, accepted)
POSTS = [
    (1, 1, "2019-01-01", "since or for with present perfect", "<p>I have lived here since/for 2010?</p>", None, 3),
    (2, 2, "2019-01-02", "", "<p>Low-score answer</p>", 1, None),
    (3, 2, "2019-01-03", "", "<p>Use <b>since</b> with a point in time.</p>", 1, None),
    (4, 1, "2019-02-01", "a or an before hour", "<p>Is it a hour or an hour?</p>", None, None),
    (5, 2, "2019-02-02", "", "<p>An hour; the h is silent.</p>", 4, None),
    (6, 1, "2019-03-01", "unanswered question", "<p>nobody answered</p>", None, None),
    (10, 1, "2020-02-01", "present perfect since vs for", "<p>See https://ell.stackexchange.com/q/1 - since 2010 or for 2010?</p>", None, None),
    (11, 1, "2020-02-02", "an hour or a hour", "<p>which article before hour</p>", None, None),
    (12, 1, "2020-02-03", "dup of unanswered", "<p>text</p>", None, None),
    (13, 1, "2020-02-04", "meaning of break a leg", "<p>idiom question</p>", None, None),
    (14, 1, "2020-02-05", "how to pronounce colonel", "<p>pronunciation</p>", None, None),
]
LINKS = [(10, 1, 3), (11, 4, 3), (12, 6, 3), (13, 1, 1)]


def write_dump(folder: Path) -> tuple[Path, Path]:
    """Write ``Posts.xml`` and ``PostLinks.xml`` in the dump's attribute format.

    Args:
        folder: Destination folder.

    Returns:
        Paths of the two files.
    """
    rows = []
    for pid, kind, created, title, body, parent, accepted in POSTS:
        attrs = f'Id="{pid}" PostTypeId="{kind}" CreationDate="{created}T00:00:00.000" Score="{pid % 3}" Body={quoteattr(body)}'
        if kind == 1:
            attrs += f" Title={quoteattr(title)}"
        if parent:
            attrs += f' ParentId="{parent}"'
        if accepted:
            attrs += f' AcceptedAnswerId="{accepted}"'
        rows.append(f"  <row {attrs} />")
    posts = folder / "Posts.xml"
    posts.write_text("<?xml version='1.0' encoding='utf-8'?>\n<posts>\n" + "\n".join(rows) + "\n</posts>\n")
    links = folder / "PostLinks.xml"
    link_rows = [f'  <row Id="{i}" PostId="{a}" RelatedPostId="{b}" LinkTypeId="{t}" />' for i, (a, b, t) in enumerate(LINKS)]
    links.write_text("<?xml version='1.0' encoding='utf-8'?>\n<postlinks>\n" + "\n".join(link_rows) + "\n</postlinks>\n")
    return posts, links


def test_build_dataset_splits_by_time_and_labels_duplicates(tmp_path):
    """Answered pre-cutoff questions are stored; later duplicates point at them."""
    posts, links = write_dump(tmp_path)
    stored, incoming, stats = build_dataset(posts, links, StackExchangeConfig(cutoff="2020-01-01", negatives_per_positive=1))

    assert [s.id for s in stored] == ["1", "4"]
    assert stored[0].answer == "Use since with a point in time.", "accepted answer is preferred over score"

    by_id = {q.id: q for q in incoming}
    assert by_id["10"].group == stored[0].group, "duplicate shares the cluster of its target"
    assert by_id["11"].group == stored[1].group
    assert "12" not in by_id, "duplicate of an unanswered question is dropped"
    assert stats["dropped_duplicates_of_unstored_questions"] == 1
    negatives = [q for q in incoming if not q.has_stored_answer]
    assert len(negatives) == 2 and {q.id for q in negatives} <= {"13", "14"}
    assert "stackexchange" not in by_id["10"].text, "links are stripped"


def test_jsonl_round_trip_and_end_to_end_report(tmp_path):
    """Prepared files reload unchanged and the full report runs on them."""
    posts, links = write_dump(tmp_path)
    stored, incoming, _ = build_dataset(posts, links, StackExchangeConfig(cutoff="2020-01-01"))
    write_jsonl(tmp_path / "cache.jsonl", stored)
    write_jsonl(tmp_path / "queries.jsonl", incoming)
    assert load_stored(tmp_path / "cache.jsonl") == stored
    assert load_incoming(tmp_path / "queries.jsonl") == incoming

    config = EvaluationConfig(targets=(0.5,), min_reused=1, bootstrap_reps=50)
    decisions, _ = collect_decisions(stored, incoming, HashingEmbedder(), config)
    assert set(decisions) >= {"bm25", "vector", "hybrid_rrf", "hybrid_weighted@0.5"}
    assert decisions["bm25"].correct[[q.id == "11" for q in incoming]].all()

    report = summarise(decisions, np.array(["dev", "test"] * 2), config)
    assert set(report["operating_points"]) == {"bm25", "vector", "hybrid_rrf", "hybrid_weighted"}
    assert 0.1 <= report["alpha_by_target"]["0.5"] <= 0.9
