from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/benchmark10"
OUT = ROOT / "figures/output"
OUT.mkdir(parents=True, exist_ok=True)

# Nature-like, colorblind-aware palette with one accent for positive-screened cases.
COLORS = {
    "positive_screened": "#C44E52",
    "negative_control": "#4C78A8",
    "abstain": "#9EA3A8",
    "ink": "#263238",
    "muted": "#67727A",
    "grid": "#D9DEE2",
    "paper": "#FBFCFC",
    "gold": "#E5A43A",
    "grounded": "#3A9D8F",
}

mpl.rcParams.update({
    "font.family": "Liberation Sans",
    "font.size": 8.5,
    "axes.titlesize": 10,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
    "axes.linewidth": 0.8,
    "figure.facecolor": COLORS["paper"],
    "axes.facecolor": COLORS["paper"],
    "savefig.facecolor": COLORS["paper"],
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
})

cases = [json.loads(x) for x in (DATA / "cases.jsonl").read_text().splitlines()]
outputs = {row["case_id"]: row for row in (json.loads(x) for x in (DATA / "model_outputs.jsonl").read_text().splitlines())}
rows = []
for i, case in enumerate(cases, 1):
    out = outputs[case["case_id"]]
    rows.append({
        "task": f"T{i:02d}",
        "case_id": case["case_id"],
        "gold": case["label"],
        "prediction": out["prediction"],
        "confidence": out["confidence"],
        "p_positive": out["probabilities"]["positive_screened"],
        "p_negative": out["probabilities"]["negative_control"],
        "p_abstain": out["probabilities"]["abstain"],
        "abstract_chars": len(case["abstract"]),
        "evidence_quotes": len(out["evidence"]),
        "grounded_quotes": sum(q.strip() in case["abstract"] for q in out["evidence"]),
        "correct": out["prediction"] == case["label"],
    })

with (OUT / "benchmark10_figure_source.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

fig = plt.figure(figsize=(7.2, 6.4), constrained_layout=False)
gs = fig.add_gridspec(2, 2, left=0.10, right=0.98, top=0.88, bottom=0.12, wspace=0.34, hspace=0.43)

# Panel A: task-level probability composition. Gold is shown by a thin outer border.
ax = fig.add_subplot(gs[0, 0])
y = np.arange(len(rows))
left = np.zeros(len(rows))
for key, label in [("p_positive", "positive screened"), ("p_negative", "negative control"), ("p_abstain", "abstain")]:
    vals = np.array([r[key] for r in rows])
    color_key = {"p_positive": "positive_screened", "p_negative": "negative_control", "p_abstain": "abstain"}[key]
    ax.barh(y, vals, left=left, height=0.62, color=COLORS[color_key], label=label, edgecolor="none")
    left += vals
for i, r in enumerate(rows):
    ax.add_patch(Rectangle((0, i - 0.31), 1, 0.62, fill=False, lw=1.25, ec=COLORS[r["gold"]], zorder=5))
    if r["prediction"] == "abstain":
        ax.text(1.015, i, "A", va="center", ha="left", color=COLORS["abstain"], fontsize=7, fontweight="bold")
ax.set_xlim(0, 1.08)
ax.set_yticks(y, [r["task"] for r in rows])
ax.invert_yaxis()
ax.set_xlabel("Model probability")
ax.set_title("A  Probability allocation per task", loc="left", fontweight="bold")
ax.grid(axis="x", color=COLORS["grid"], lw=0.6)
ax.set_axisbelow(True)
ax.spines[["top", "right", "left"]].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend(loc="upper left", frameon=False, ncol=3, bbox_to_anchor=(0.0, -0.20), handlelength=1.2, columnspacing=0.8)

# Panel B: confusion matrix as counts and row-normalized shading.
ax = fig.add_subplot(gs[0, 1])
labels = ["positive\nscreened", "negative\ncontrol", "abstain"]
mat = np.array([[sum(r["gold"] == "positive_screened" and r["prediction"] == p for r in rows) for p in ["positive_screened", "negative_control", "abstain"]],
                [sum(r["gold"] == "negative_control" and r["prediction"] == p for r in rows) for p in ["positive_screened", "negative_control", "abstain"]]])
row_norm = mat / mat.sum(axis=1, keepdims=True)
im = ax.imshow(row_norm, cmap=mpl.colors.LinearSegmentedColormap.from_list("blue_red", ["#F4F6F7", "#C44E52"]), vmin=0, vmax=1, aspect="auto")
for i in range(2):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]}\n({row_norm[i,j]:.0%})", ha="center", va="center", color=COLORS["ink"] if row_norm[i,j] < .65 else "white", fontsize=8)
ax.set_xticks(range(3), labels)
ax.set_yticks(range(2), ["positive\nscreened", "negative\ncontrol"])
ax.set_xlabel("Prediction")
ax.set_title("B  Error anatomy", loc="left", fontweight="bold")
ax.spines[:].set_visible(False)
ax.tick_params(length=0)
ax.text(0, -0.67, "row-normalized fraction", transform=ax.transAxes, color=COLORS["muted"], fontsize=7)

# Panel C: class recall/F1 side-by-side, with 0.5 reference.
ax = fig.add_subplot(gs[1, 0])
metrics = {"positive_screened": {"recall": .4, "f1": .5}, "negative_control": {"recall": .8, "f1": .8}}
classes = ["positive screened", "negative control"]
xx = np.arange(2)
width = .34
recall = [metrics[c]["recall"] for c in ["positive_screened", "negative_control"]]
f1 = [metrics[c]["f1"] for c in ["positive_screened", "negative_control"]]
ax.bar(xx - width/2, recall, width, color=[COLORS["positive_screened"], COLORS["negative_control"]], alpha=.95, label="recall")
ax.bar(xx + width/2, f1, width, color=[COLORS["positive_screened"], COLORS["negative_control"]], alpha=.38, label="F1")
for x, val in zip(xx - width/2, recall): ax.text(x, val + .035, f"{val:.2f}", ha="center", fontsize=8)
for x, val in zip(xx + width/2, f1): ax.text(x, val + .035, f"{val:.2f}", ha="center", fontsize=8)
ax.axhline(.5, ls="--", lw=.8, color=COLORS["muted"])
ax.text(1.48, .52, "0.50 reference", color=COLORS["muted"], fontsize=7, ha="right")
ax.set_ylim(0, 1.08)
ax.set_xticks(xx, classes)
ax.set_ylabel("Score")
ax.set_title("C  Performance is asymmetric", loc="left", fontweight="bold")
ax.legend(frameon=False, ncol=2, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color=COLORS["grid"], lw=.6)
ax.set_axisbelow(True)

# Panel D: grounded evidence versus correctness, and abstention concentration.
ax = fig.add_subplot(gs[1, 1])
metric_names = ["accuracy", "evidence\ngrounding", "positive\nrecall", "negative\nrecall"]
metric_vals = [.60, 1.00, .40, .80]
bar_colors = [COLORS["ink"], COLORS["grounded"], COLORS["positive_screened"], COLORS["negative_control"]]
bars = ax.bar(np.arange(4), metric_vals, color=bar_colors, width=.64)
for b, v in zip(bars, metric_vals): ax.text(b.get_x()+b.get_width()/2, v+.035, f"{v:.2f}", ha="center", fontsize=8)
ax.set_ylim(0, 1.12)
ax.set_xticks(np.arange(4), metric_names)
ax.set_ylabel("Fraction")
ax.set_title("D  Grounded ≠ correct", loc="left", fontweight="bold")
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color=COLORS["grid"], lw=.6)
ax.set_axisbelow(True)

fig.suptitle("A grounded but conservative classifier misses screened positives", x=0.10, y=0.955, ha="left", fontsize=13, fontweight="bold", color=COLORS["ink"])
fig.text(0.10, 0.918, "Ten-task Track S benchmark · gpt-6-luna · opaque shuffled task IDs · abstract/metadata-only input", fontsize=8.3, color=COLORS["muted"])
fig.text(0.10, 0.045, "Thin border = gold class. A = abstain. All 2 abstentions occurred in the positive-screened class. Evidence grounding is reported separately from classification quality.", fontsize=7.1, color=COLORS["muted"])

# Render-time alignment gate: all four comparable grid panels must share width
# and height within 1.5 pt. The manifest is retained for independent QA.
fig.canvas.draw()
panel_axes = {"A": fig.axes[0], "B": fig.axes[1], "C": fig.axes[2], "D": fig.axes[3]}
fig_w_pt, fig_h_pt = fig.get_size_inches() * 72
layout = []
for panel_id, axis in panel_axes.items():
    box = axis.get_position()
    layout.append({"id": panel_id, "bbox_pt": [box.x0 * fig_w_pt, box.y0 * fig_h_pt, box.x1 * fig_w_pt, box.y1 * fig_h_pt]})
widths = [item["bbox_pt"][2] - item["bbox_pt"][0] for item in layout]
heights = [item["bbox_pt"][3] - item["bbox_pt"][1] for item in layout]
if max(widths) - min(widths) > 1.5 or max(heights) - min(heights) > 1.5:
    raise RuntimeError("panel alignment gate failed: comparable panels differ by more than 1.5 pt")
(OUT / "benchmark10_panel_alignment.json").write_text(json.dumps({"schema_version": 1, "backend": "python-matplotlib", "figure": {"width_pt": fig_w_pt, "height_pt": fig_h_pt}, "panels": layout, "row_groups": [["A", "B"], ["C", "D"]], "column_groups": [["A", "C"], ["B", "D"]], "tolerance_pt": 1.5, "status": "pass"}, indent=2) + "\n")

fig.savefig(OUT / "benchmark10_diagnostic_figure.png", dpi=320, bbox_inches="tight")
fig.savefig(OUT / "benchmark10_diagnostic_figure.pdf", bbox_inches="tight")
fig.savefig(OUT / "benchmark10_diagnostic_figure.svg", bbox_inches="tight")
plt.close(fig)
print(f"wrote {OUT / 'benchmark10_diagnostic_figure.png'}")
