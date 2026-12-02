"""Build the reuse evaluation set from CLINC150 (Larson et al., 2019).

Stored questions are the in-scope training queries; each intent stands for one
stored answer, so reusing the answer of a stored query is correct when its
intent matches. Incoming questions are the in-scope validation and test
queries plus all out-of-scope queries outside training. Out-of-scope queries
have no stored answer and must go to the LLM. Incoming questions are split into
dev and test by a seeded hash rather than by the official split, so both halves
hold a similar share of out-of-scope queries.
"""

import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from answer_reuse.data.dataset import IncomingQuestion, StoredQuestion, seeded_split

OUT_OF_SCOPE = "oos"


@dataclass(frozen=True)
class ClincConfig:
    """Choices that define the CLINC150 evaluation set.

    Attributes:
        stored_per_intent: Training queries kept per intent (at most 100).
        seed: Seed for subsampling and the dev/test split.
    """

    stored_per_intent: int = 100
    seed: int = 13


def build_dataset(path: Path, config: ClincConfig) -> tuple[list[StoredQuestion], list[IncomingQuestion], dict]:
    """Read ``data_full.json`` and build stored and incoming questions.

    Args:
        path: ``data_full.json`` from the CLINC150 repository.
        config: Cache size and seed.

    Returns:
        Stored questions, incoming questions and counts.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    by_intent: dict[str, list[str]] = defaultdict(list)
    for text, intent in data["train"]:
        by_intent[intent].append(text)
    rng = random.Random(config.seed)
    stored = []
    for intent in sorted(by_intent):
        texts = by_intent[intent]
        if config.stored_per_intent < len(texts):
            texts = rng.sample(texts, config.stored_per_intent)
        stored.extend(
            StoredQuestion(
                id=f"train-{intent}-{i}",
                text=text,
                group=intent,
                answer=f"[stored answer for intent '{intent}']",
            )
            for i, text in enumerate(texts)
        )

    incoming = []
    for split_name in ("val", "test", "oos_train", "oos_val", "oos_test"):
        for i, (text, intent) in enumerate(data[split_name]):
            key = f"{split_name}-{i}"
            incoming.append(
                IncomingQuestion(
                    id=key,
                    text=text,
                    split=seeded_split(key, config.seed),
                    group=None if intent == OUT_OF_SCOPE else intent,
                )
            )
    stats = {
        "intents": len(by_intent),
        "stored_questions": len(stored),
        "incoming_in_scope": sum(q.has_stored_answer for q in incoming),
        "incoming_out_of_scope": sum(not q.has_stored_answer for q in incoming),
        "dev": sum(q.split == "dev" for q in incoming),
        "test": sum(q.split == "test" for q in incoming),
    }
    return stored, incoming, stats
