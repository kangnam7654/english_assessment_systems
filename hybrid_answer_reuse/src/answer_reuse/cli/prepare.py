"""Build stored and incoming questions for one dataset."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from answer_reuse.data import clinc, stackexchange
from answer_reuse.data.dataset import write_jsonl
from answer_reuse.data.sources import SOURCES
from answer_reuse.paths import data_dir


def main(argv: list[str] | None = None) -> int:
    """Write ``stored.jsonl``, ``incoming.jsonl`` and ``manifest.json``.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=sorted(SOURCES), default="clinc150")
    parser.add_argument("--data-dir", type=Path, default=data_dir())
    parser.add_argument("--stored-per-intent", type=int, default=clinc.ClincConfig.stored_per_intent,
                        help="CLINC150 only: training queries kept per intent.")
    parser.add_argument("--cutoff", default=stackexchange.StackExchangeConfig.cutoff,
                        help="ELL only: stored questions are created before this date.")
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args(argv)

    source = SOURCES[args.dataset]
    raw = args.data_dir / source.name / "raw"
    if source.name == "clinc150":
        config = clinc.ClincConfig(stored_per_intent=args.stored_per_intent, seed=args.seed)
        stored, incoming, stats = clinc.build_dataset(raw / source.filename, config)
    else:
        config = stackexchange.StackExchangeConfig(cutoff=args.cutoff, seed=args.seed)
        stored, incoming, stats = stackexchange.build_dataset(
            raw / "ell" / "Posts.xml", raw / "ell" / "PostLinks.xml", config
        )
    out = args.data_dir / source.name / "prepared"
    write_jsonl(out / "stored.jsonl", stored)
    write_jsonl(out / "incoming.jsonl", incoming)
    manifest = {
        "dataset": source.name,
        "source": {"url": source.url, "sha256": source.sha256, "license": source.license},
        "config": asdict(config),
        "counts": stats,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
