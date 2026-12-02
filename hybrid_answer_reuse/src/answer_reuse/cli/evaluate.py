"""Compare BM25, vector and hybrid reuse decisions on the prepared evaluation set."""

import argparse
import json
import platform
from dataclasses import asdict
from datetime import date
from pathlib import Path

import numpy as np

from answer_reuse.data.dataset import load_incoming, load_stored
from answer_reuse.data.sources import SOURCES
from answer_reuse.evaluation.report import markdown_table
from answer_reuse.evaluation.runner import (
    ALPHAS,
    EvaluationConfig,
    collect_decisions,
    summarise,
)
from answer_reuse.paths import data_dir
from answer_reuse.search.embedders import (
    DEFAULT_MODEL,
    DEFAULT_REVISION,
    HashingEmbedder,
)


def main(argv: list[str] | None = None) -> int:
    """Run the comparison and write a JSON result file.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=sorted(SOURCES), default="clinc150")
    parser.add_argument("--data-dir", type=Path, default=data_dir())
    parser.add_argument("--output", type=Path, default=None, help="Default: <data-dir>/results/<dataset>.json")
    parser.add_argument("--embedder", choices=["sentence-transformers", "hashing"], default="sentence-transformers")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--revision", default=DEFAULT_REVISION)
    parser.add_argument("--device", default=None)
    parser.add_argument("--limit-stored", type=int, default=None, help="Use only the first N stored questions (smoke runs).")
    args = parser.parse_args(argv)

    prepared = args.data_dir / args.dataset / "prepared"
    stored = load_stored(prepared / "stored.jsonl")
    incoming = load_incoming(prepared / "incoming.jsonl")
    if args.limit_stored:
        stored = stored[: args.limit_stored]
    if args.embedder == "hashing":
        embedder = HashingEmbedder()
    else:
        from answer_reuse.search.embedders import SentenceTransformerEmbedder

        embedder = SentenceTransformerEmbedder(args.model, revision=args.revision, device=args.device)

    config = EvaluationConfig()
    decisions, timing = collect_decisions(
        stored, incoming, embedder, config, cache_dir=args.data_dir / "embeddings"
    )
    splits = np.asarray([q.split for q in incoming])
    report = summarise(decisions, splits, config)
    manifest_path = prepared / "manifest.json"
    results = {
        "date": date.today().isoformat(),
        "dataset": json.loads(manifest_path.read_text()) if manifest_path.exists() else None,
        "stored_questions_used": len(stored),
        "embedder": embedder.name,
        "alpha_grid": list(ALPHAS),
        "config": asdict(config),
        "environment": {"python": platform.python_version(), "machine": platform.machine(), "system": platform.system()},
        "timing": timing,
        "report": report,
    }
    output = args.output or args.data_dir / "results" / f"{args.dataset}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(markdown_table(results))
    print(f"\nalpha by target: {report['alpha_by_target']}")
    print(f"top-1 on answerable: {json.dumps(report['top1_accuracy_on_answerable'])}")
    print(f"paired differences: {json.dumps(report['paired_differences'], indent=1)}")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
