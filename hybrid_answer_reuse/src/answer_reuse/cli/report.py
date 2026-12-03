"""Render the results table and chart from a saved evaluation JSON."""

import argparse
import json
from pathlib import Path

from answer_reuse.evaluation.report import markdown_table, svg_chart

TEXT = {
    "en": {
        "title": "{dataset} test split: LLM calls vs. reuse precision",
        "x_label": "Questions sent to the LLM",
        "y_label": "Reuse precision",
        "note": "Lines sweep the reuse threshold (points with 30+ reuses). Dots: threshold chosen on dev. {model}, 1 run.",
        "labels": None,
        "marker": "dev-chosen threshold",
        "target": "target",
    },
    "ko": {
        "title": "{dataset} test: LLM 호출 비율과 재사용 정답률",
        "x_label": "LLM으로 보낸 질문 비율",
        "y_label": "재사용 답 정답률",
        "note": "선은 재사용 임계값을 바꿔 가며 그렸다(재사용 30건 이상). 점은 dev에서 고른 임계값. {model}, 1회 실행.",
        "labels": {
            "bm25": "BM25만",
            "vector": "벡터만",
            "hybrid_rrf": "하이브리드 (RRF)",
            "hybrid_weighted": "하이브리드 (가중합)",
        },
        "marker": "dev에서 고른 임계값",
        "target": "목표",
    },
}


def main(argv: list[str] | None = None) -> int:
    """Write an SVG chart and print the Markdown table for one result file.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path, help="JSON written by answer-reuse-evaluate.")
    parser.add_argument("--chart", type=Path, default=None, help="Where to write the SVG chart.")
    parser.add_argument("--lang", choices=sorted(TEXT), default="en")
    args = parser.parse_args(argv)

    results = json.loads(args.result.read_text(encoding="utf-8"))
    print(markdown_table(results))
    if args.chart is not None:
        text = TEXT[args.lang]
        dataset = results["dataset"]["dataset"].upper()
        model = results["embedder"].split("@")[0].split("/")[-1]
        svg = svg_chart(
            results,
            title=text["title"].format(dataset=dataset),
            x_label=text["x_label"],
            y_label=text["y_label"],
            note=text["note"].format(model=model),
            labels=text["labels"],
            marker_label=text["marker"],
            target_label=text["target"],
        )
        args.chart.parent.mkdir(parents=True, exist_ok=True)
        args.chart.write_text(svg, encoding="utf-8")
        print(f"Wrote {args.chart}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
