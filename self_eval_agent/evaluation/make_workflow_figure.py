"""Create the code-aligned workflow figure for the conference manuscript."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


OUT_DIR = Path(__file__).parent / "figures"


def box(ax, x, y, width, height, title, body, color):
    patch = FancyBboxPatch(
        (x, y), width, height,
        boxstyle="round,pad=0.012,rounding_size=0.025",
        facecolor=color,
        edgecolor="#1F2937",
        linewidth=1.25,
    )
    ax.add_patch(patch)
    ax.text(x + width / 2, y + height * 0.66, title, ha="center", va="center", fontsize=10.0, fontweight="bold")
    ax.text(x + width / 2, y + height * 0.29, body, ha="center", va="center", fontsize=8.6, linespacing=1.25)


def arrow(ax, start, end, label="", color="#334155", bend=0.0):
    style = f"arc3,rad={bend}"
    ax.add_patch(
        FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12, linewidth=1.2, color=color, connectionstyle=style)
    )
    if label:
        x = (start[0] + end[0]) / 2
        y = (start[1] + end[1]) / 2
        ax.text(x, y + 0.015, label, ha="center", va="bottom", fontsize=8.0, color=color)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.5, 5.3))
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    box(ax, 0.04, 0.82, 0.18, 0.09, "User Request", "Prompt / file context", "#DBEAFE")
    box(ax, 0.29, 0.82, 0.19, 0.09, "API Controller", "Run and cancellation", "#E0E7FF")
    box(ax, 0.55, 0.82, 0.20, 0.09, "Generator", "Draft candidate", "#EDE9FE")

    box(ax, 0.55, 0.62, 0.20, 0.10, "Critic", "Five scores / JSON", "#CCFBF1")
    box(ax, 0.55, 0.43, 0.20, 0.11, "Validation", "Validate; fallback;\nfeedback recovery", "#FEF3C7")
    box(ax, 0.55, 0.23, 0.20, 0.11, "Decision", "Mean >= 7.5?\nOptional min. gate", "#DCFCE7")

    box(ax, 0.25, 0.23, 0.20, 0.11, "Refiner", "Revision from feedback", "#FCE7F3")
    box(ax, 0.80, 0.23, 0.16, 0.11, "Accepted", "Return candidate", "#D1FAE5")
    box(ax, 0.25, 0.03, 0.23, 0.12, "Safety-Cap", "Pass 5: final Critic", "#FEE2E2")
    box(ax, 0.72, 0.03, 0.24, 0.12, "Cap Response", "Latest by default", "#D1FAE5")

    arrow(ax, (0.22, 0.865), (0.29, 0.865))
    arrow(ax, (0.48, 0.865), (0.55, 0.865))
    arrow(ax, (0.65, 0.82), (0.65, 0.72))
    arrow(ax, (0.65, 0.62), (0.65, 0.54))
    arrow(ax, (0.65, 0.43), (0.65, 0.34))
    arrow(ax, (0.55, 0.285), (0.45, 0.285), "No")
    arrow(ax, (0.45, 0.29), (0.55, 0.66), "Re-evaluate", bend=-0.35)
    arrow(ax, (0.75, 0.285), (0.80, 0.285), "Yes")
    arrow(ax, (0.61, 0.23), (0.48, 0.13), "Pass 5", color="#B91C1C", bend=0.10)
    arrow(ax, (0.48, 0.09), (0.72, 0.09), "Return latest", color="#B91C1C")

    png = OUT_DIR / "fig1_workflow.png"
    pdf = OUT_DIR / "fig1_workflow.pdf"
    fig.savefig(png, dpi=500, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
