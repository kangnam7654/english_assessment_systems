"""Records for prepared evaluation sets and their JSONL storage."""

import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class StoredQuestion:
    """A question that already has an answer and may be reused.

    Attributes:
        id: Identifier within its source dataset.
        text: Text used for search.
        group: Label shared by questions that one answer serves (an intent, or a
            cluster of questions linked as duplicates).
        answer: Answer that would be returned on reuse.
    """

    id: str
    text: str
    group: str
    answer: str


@dataclass(frozen=True)
class IncomingQuestion:
    """A new question that is answered from the cache or by the LLM.

    Attributes:
        id: Identifier within its source dataset.
        text: Text used for search.
        split: ``"dev"`` for choosing settings, ``"test"`` for reporting.
        group: Group of the stored questions whose answer is correct for it, or
            ``None`` if no stored answer is correct and the LLM must be called.
    """

    id: str
    text: str
    split: Literal["dev", "test"]
    group: str | None

    @property
    def has_stored_answer(self) -> bool:
        """Whether a correct stored answer exists.

        Returns:
            True if ``group`` is set.
        """
        return self.group is not None


def write_jsonl(path: Path, records: Iterable[StoredQuestion | IncomingQuestion]) -> int:
    """Write dataclass records as one JSON object per line.

    Args:
        path: Destination file; parent folders are created.
        records: Records to write.

    Returns:
        Number of records written.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")
            count += 1
    return count


def _read(path: Path) -> Iterator[dict]:
    """Yield parsed JSON lines.

    Args:
        path: JSONL file.

    Yields:
        One dictionary per non-empty line.
    """
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def load_stored(path: Path) -> list[StoredQuestion]:
    """Load stored questions.

    Args:
        path: ``stored.jsonl`` written by the prepare step.

    Returns:
        Stored questions in file order.
    """
    return [StoredQuestion(**row) for row in _read(path)]


def load_incoming(path: Path) -> list[IncomingQuestion]:
    """Load incoming questions.

    Args:
        path: ``incoming.jsonl`` written by the prepare step.

    Returns:
        Incoming questions in file order.
    """
    return [IncomingQuestion(**row) for row in _read(path)]


def seeded_split(key: str, seed: int) -> Literal["dev", "test"]:
    """Assign an item to dev or test by a seeded hash, about half each.

    Args:
        key: Stable identifier of the item.
        seed: Split seed.

    Returns:
        ``"dev"`` or ``"test"``.
    """
    import hashlib

    digest = hashlib.sha256(f"{seed}:{key}".encode()).digest()
    return "dev" if digest[0] % 2 == 0 else "test"
