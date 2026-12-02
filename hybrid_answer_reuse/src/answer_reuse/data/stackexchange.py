"""Turn ``Posts.xml`` and ``PostLinks.xml`` into a time-split reuse evaluation set.

Stored questions are answered questions created before a cutoff date. Incoming
questions are created on or after it. An incoming question is a positive when
the community closed it as a duplicate of a stored question; its gold label is
the cluster of questions joined by duplicate links. Reusing the answer of any
stored question in that cluster counts as correct. Negatives are later
questions with no duplicate link, sampled to a fixed ratio.
"""

import random
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from answer_reuse.data.dataset import IncomingQuestion, StoredQuestion, seeded_split
from answer_reuse.text import html_to_text

DUPLICATE_LINK = "3"
"""``LinkTypeId`` that marks "closed as duplicate of" in the dump."""


@dataclass(frozen=True)
class StackExchangeConfig:
    """Choices that define the evaluation set.

    Attributes:
        cutoff: ISO date; stored questions are strictly before it.
        negatives_per_positive: Non-duplicate incoming questions per duplicate.
        body_chars: Characters of cleaned body kept after the title.
        answer_chars: Characters of cleaned answer kept.
        seed: Seed for negative sampling and the dev/test split.
    """

    cutoff: str = "2020-01-01"
    negatives_per_positive: float = 1.0
    body_chars: int = 1000
    answer_chars: int = 2000
    seed: int = 13


@dataclass
class _Question:
    """Fields kept from a question row while scanning."""

    id: int
    created: str
    title: str
    body: str
    accepted: int | None


def _rows(path: Path) -> Iterator[ET.Element]:
    """Stream ``<row>`` elements without holding the whole file.

    Args:
        path: Dump XML file.

    Yields:
        Each row element; it is cleared after the caller moves on.
    """
    for _, element in ET.iterparse(path, events=("end",)):
        if element.tag == "row":
            yield element
            element.clear()


def question_text(title: str, body_html: str, body_chars: int) -> str:
    """Build the search text of a question.

    Args:
        title: Question title.
        body_html: Question body HTML.
        body_chars: Maximum characters of cleaned body to keep.

    Returns:
        ``title`` and the shortened body on two lines.
    """
    body = html_to_text(body_html)[:body_chars]
    return f"{title.strip()}\n{body}".strip()


class _Clusters:
    """Union-find over question ids joined by duplicate links."""

    def __init__(self) -> None:
        """Start with every id in its own cluster."""
        self._parent: dict[int, int] = {}

    def find(self, item: int) -> int:
        """Return the representative id of an item's cluster.

        Args:
            item: Question id.

        Returns:
            Root id of the cluster.
        """
        self._parent.setdefault(item, item)
        while self._parent[item] != item:
            self._parent[item] = self._parent[self._parent[item]]
            item = self._parent[item]
        return item

    def join(self, a: int, b: int) -> None:
        """Merge the clusters of two ids, keeping the smaller root.

        Args:
            a: Question id.
            b: Question id.
        """
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self._parent[max(ra, rb)] = min(ra, rb)


def build_dataset(
    posts_xml: Path, links_xml: Path, config: StackExchangeConfig
) -> tuple[list[StoredQuestion], list[IncomingQuestion], dict]:
    """Read the dump and build stored and incoming questions.

    Args:
        posts_xml: ``Posts.xml`` from the dump.
        links_xml: ``PostLinks.xml`` from the dump.
        config: Cutoff, sampling and text-length choices.

    Returns:
        Stored questions sorted by id, incoming questions sorted by id, and counts
        describing what was kept and dropped.
    """
    questions: dict[int, _Question] = {}
    answers: dict[int, list[tuple[int, int, str]]] = defaultdict(list)
    for row in _rows(posts_xml):
        kind = row.get("PostTypeId")
        if kind == "1":
            accepted = row.get("AcceptedAnswerId")
            questions[int(row.get("Id"))] = _Question(
                id=int(row.get("Id")),
                created=row.get("CreationDate", ""),
                title=row.get("Title", ""),
                body=row.get("Body", ""),
                accepted=int(accepted) if accepted else None,
            )
        elif kind == "2" and row.get("ParentId"):
            answers[int(row.get("ParentId"))].append(
                (int(row.get("Id")), int(row.get("Score", "0")), row.get("Body", ""))
            )

    duplicate_of: dict[int, set[int]] = defaultdict(set)
    clusters = _Clusters()
    for row in _rows(links_xml):
        if row.get("LinkTypeId") == DUPLICATE_LINK:
            source, target = int(row.get("PostId")), int(row.get("RelatedPostId"))
            duplicate_of[source].add(target)
            clusters.join(source, target)

    stored: dict[int, StoredQuestion] = {}
    for q in questions.values():
        if q.created >= config.cutoff or not answers.get(q.id):
            continue
        candidates = answers[q.id]
        chosen = next((a for a in candidates if a[0] == q.accepted), None)
        if chosen is None:
            chosen = max(candidates, key=lambda a: (a[1], -a[0]))
        stored[q.id] = StoredQuestion(
            id=str(q.id),
            text=question_text(q.title, q.body, config.body_chars),
            group=str(clusters.find(q.id)),
            answer=html_to_text(chosen[2])[: config.answer_chars],
        )

    later = sorted((q for q in questions.values() if q.created >= config.cutoff), key=lambda q: q.id)
    stored_groups = {item.group for item in stored.values()}
    positives, negative_pool = [], []
    dropped_unstored_target = dropped_linked = 0
    for q in later:
        targets = duplicate_of.get(q.id, set())
        if any(t in stored for t in targets):
            positives.append((q, str(clusters.find(q.id))))
        elif targets:
            dropped_unstored_target += 1
        elif str(clusters.find(q.id)) in stored_groups:
            dropped_linked += 1
        else:
            negative_pool.append(q)
    rng = random.Random(config.seed)
    n_negatives = min(len(negative_pool), round(len(positives) * config.negatives_per_positive))
    negatives = rng.sample(negative_pool, n_negatives)

    incoming = [
        IncomingQuestion(
            id=str(q.id),
            text=question_text(q.title, q.body, config.body_chars),
            split=seeded_split(str(q.id), config.seed),
            group=group,
        )
        for q, group in sorted(positives + [(q, None) for q in negatives], key=lambda pair: pair[0].id)
    ]
    stats = {
        "questions_in_dump": len(questions),
        "stored_questions": len(stored),
        "incoming_duplicates": len(positives),
        "incoming_non_duplicates": len(negatives),
        "non_duplicate_pool": len(negative_pool),
        "dropped_duplicates_of_unstored_questions": dropped_unstored_target,
        "dropped_targets_of_links_to_stored_questions": dropped_linked,
        "dev": sum(1 for item in incoming if item.split == "dev"),
        "test": sum(1 for item in incoming if item.split == "test"),
    }
    return [stored[key] for key in sorted(stored)], incoming, stats
