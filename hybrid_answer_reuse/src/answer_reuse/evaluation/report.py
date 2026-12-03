"""Render evaluation results as a Markdown table and an SVG chart."""

from html import escape

LABELS = {
    "bm25": "BM25 only",
    "vector": "Vector only",
    "hybrid_rrf": "Hybrid (RRF)",
    "hybrid_weighted": "Hybrid (weighted)",
}
SLOTS = {"bm25": 1, "vector": 2, "hybrid_weighted": 3, "hybrid_rrf": 4}
"""Fixed categorical slot per method, so a method keeps its colour in every chart."""

_STYLE = """
.surface { fill: #ffffff; } .ink { fill: #1f2328; } .muted { fill: #57606a; }
.grid { stroke: #eaeef2; } .frame { stroke: #8c959f; fill: none; } .ref { stroke: #1f2328; }
.l1 { stroke: #257de0; } .l2 { stroke: #f47230; } .l3 { stroke: #00b894; } .l4 { stroke: #f2a600; }
.f1 { fill: #257de0; } .f2 { fill: #f47230; } .f3 { fill: #00b894; } .f4 { fill: #f2a600; }
.curve { fill: none; } .dot { stroke: #ffffff; stroke-width: 2; }
@media (prefers-color-scheme: dark) {
  .surface { fill: #191919; } .ink { fill: #efefef; } .muted { fill: #9c9c9c; }
  .grid { stroke: #2d2d2d; } .frame { stroke: #5c5c5c; } .ref { stroke: #efefef; }
  .l1 { stroke: #338ced; } .l2 { stroke: #e76624; } .l3 { stroke: #00a888; } .l4 { stroke: #d28e05; }
  .f1 { fill: #338ced; } .f2 { fill: #e76624; } .f3 { fill: #00a888; } .f4 { fill: #d28e05; }
  .dot { stroke: #191919; }
}
"""


def _pct(value: float | None) -> str:
    """Format a rate as a percentage with one decimal.

    Args:
        value: Rate between 0 and 1, or ``None``.

    Returns:
        Text such as ``"61.2%"`` or ``"-"``.
    """
    return "-" if value is None else f"{value * 100:.1f}%"


def markdown_table(results: dict) -> str:
    """Summarise the test operating points.

    Args:
        results: Result dictionary written by the evaluate command.

    Returns:
        Markdown table with one row per method and target.
    """
    lines = [
        "| Target precision | Method | Threshold | LLM calls (test) | Reuse precision (test) | Answerable reused correctly | Unanswerable reused |",
        "|---|---|---|---|---|---|---|",
    ]
    report = results["report"]
    for target in results["config"]["targets"]:
        for name, label in LABELS.items():
            entry = next(e for e in report["operating_points"][name] if e["target"] == target)
            if entry["threshold"] is None:
                lines.append(f"| {target:.2f} | {label} | none met target on dev | 100% | - | 0% | 0% |")
                continue
            if name == "hybrid_weighted":
                label = f"{label}, alpha={entry['variant'].split('@')[1]}"
            test = entry["test"]
            ci = entry["test_bootstrap_95"]["llm_call_rate"]
            lines.append(
                f"| {target:.2f} | {label} | {entry['threshold']:.3f} | "
                f"{test['llm_calls']}/{test['questions']} = {_pct(test['llm_call_rate'])} "
                f"[{_pct(ci[0])}, {_pct(ci[1])}] | {_pct(test['reuse_precision'])} | "
                f"{_pct(test['answerable_reused_correctly'])} | {_pct(test['unanswerable_reused'])} |"
            )
    return "\n".join(lines)


def svg_chart(
    results: dict,
    *,
    title: str,
    x_label: str,
    y_label: str,
    note: str,
    labels: dict[str, str] | None = None,
    marker_label: str = "dev-chosen threshold",
    target_label: str = "target",
    min_reused: int = 30,
) -> str:
    """Draw reuse precision against LLM call rate on the test split.

    Each method is a line over all thresholds; a dot marks the threshold chosen
    on dev for the main precision target, which is drawn as a dashed line.
    Colours follow ``SLOTS`` and switch to dark-mode steps with the viewer's theme.

    Args:
        results: Result dictionary written by the evaluate command.
        title: Heading drawn above the plot.
        x_label: Horizontal axis label.
        y_label: Vertical axis label.
        note: Small caption under the plot.
        labels: Legend text per method; defaults to ``LABELS``.
        marker_label: Legend text for the operating-point dot.
        target_label: Text placed next to the target line.
        min_reused: Curve points with fewer reused answers are left out,
            because their precision rests on a handful of questions.

    Returns:
        Standalone SVG text.
    """
    labels = labels or LABELS
    width, height = 720, 440
    left, right, top, bottom = 70, 210, 56, 70
    plot_w, plot_h = width - left - right, height - top - bottom
    x_min, x_max = 0.0, 1.0
    y_min, y_max = 0.5, 1.0

    def sx(v: float) -> float:
        """Map a call rate to an x pixel, clamped to the plot.

        Args:
            v: LLM call rate.

        Returns:
            Horizontal SVG coordinate.
        """
        return left + (min(max(v, x_min), x_max) - x_min) / (x_max - x_min) * plot_w

    def sy(v: float) -> float:
        """Map a precision to a y pixel, clamped to the plot.

        Args:
            v: Reuse precision.

        Returns:
            Vertical SVG coordinate.
        """
        return top + (1 - (min(max(v, y_min), y_max) - y_min) / (y_max - y_min)) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'font-family="system-ui, -apple-system, Segoe UI, sans-serif" role="img" aria-label="{escape(title)}">',
        f"<style>{_STYLE}</style>",
        f'<rect class="surface" width="{width}" height="{height}"/>',
        f'<text class="ink" x="{left}" y="30" font-size="16" font-weight="600">{escape(title)}</text>',
    ]
    for i in range(6):
        xv = x_min + i * (x_max - x_min) / 5
        yv = y_min + i * (y_max - y_min) / 5
        parts.append(f'<line class="grid" x1="{sx(xv):.1f}" y1="{top}" x2="{sx(xv):.1f}" y2="{top + plot_h}"/>')
        parts.append(f'<line class="grid" x1="{left}" y1="{sy(yv):.1f}" x2="{left + plot_w}" y2="{sy(yv):.1f}"/>')
        parts.append(f'<text class="muted" x="{sx(xv):.1f}" y="{top + plot_h + 18}" font-size="12" text-anchor="middle">{xv * 100:.0f}%</text>')
        parts.append(f'<text class="muted" x="{left - 8}" y="{sy(yv) + 4:.1f}" font-size="12" text-anchor="end">{yv * 100:.0f}%</text>')
    target = results["config"]["targets"][0]
    parts.append(
        f'<line class="ref" x1="{left}" y1="{sy(target):.1f}" x2="{left + plot_w}" y2="{sy(target):.1f}" '
        f'stroke-dasharray="4 4" stroke-width="1"/>'
    )
    parts.append(f'<text class="muted" x="{left + 6}" y="{sy(target) - 6:.1f}" font-size="11">{escape(target_label)} {target:.2f}</text>')
    parts.append(f'<rect class="frame" x="{left}" y="{top}" width="{plot_w}" height="{plot_h}"/>')
    parts.append(f'<text class="ink" x="{left + plot_w / 2}" y="{height - 30}" font-size="13" text-anchor="middle">{escape(x_label)}</text>')
    parts.append(
        f'<text class="ink" transform="translate(20 {top + plot_h / 2}) rotate(-90)" font-size="13" '
        f'text-anchor="middle">{escape(y_label)}</text>'
    )
    parts.append(f'<text class="muted" x="{left}" y="{height - 10}" font-size="11">{escape(note)}</text>')

    for row, (name, slot) in enumerate(SLOTS.items()):
        curve = [p for p in results["report"]["test_curves"][name] if p.get("reused", 0) >= min_reused]
        points = " ".join(f"{sx(p['llm_call_rate']):.1f},{sy(p['reuse_precision']):.1f}" for p in curve)
        dash = ' stroke-dasharray="6 4"' if name == "hybrid_rrf" else ""
        parts.append(f'<polyline class="l{slot} curve" points="{points}" stroke-width="2"{dash}/>')
        entry = next(e for e in results["report"]["operating_points"][name] if e["target"] == target)
        if entry["threshold"] is not None:
            test = entry["test"]
            parts.append(
                f'<circle class="f{slot} dot" cx="{sx(test["llm_call_rate"]):.1f}" '
                f'cy="{sy(test["reuse_precision"]):.1f}" r="5"/>'
            )
        ly = top + 14 + row * 22
        parts.append(f'<line class="l{slot}" x1="{left + plot_w + 16}" y1="{ly}" x2="{left + plot_w + 40}" y2="{ly}" stroke-width="3"{dash}/>')
        parts.append(f'<text class="ink" x="{left + plot_w + 46}" y="{ly + 4}" font-size="12">{escape(labels[name])}</text>')
    legend_y = top + 14 + len(SLOTS) * 22
    parts.append(f'<circle class="ink" cx="{left + plot_w + 28}" cy="{legend_y}" r="4"/>')
    parts.append(f'<text class="ink" x="{left + plot_w + 46}" y="{legend_y + 4}" font-size="12">{escape(marker_label)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"
