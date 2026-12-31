"""Figures for the paper, drawn from results/. Needs matplotlib and Pillow."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

HERE = Path(__file__).parent
RESULTS = HERE.parent / "results"
INK, SOFT, GRID, BLUE, ORANGE = "#191919", "#666666", "#dddddd", "#257de0", "#f47230"
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8, "axes.edgecolor": SOFT, "axes.linewidth": .6,
                     "axes.spines.top": False, "axes.spines.right": False, "xtick.color": INK, "ytick.color": INK})


def load(name):
    return json.loads((RESULTS / name / "summary.json").read_text(encoding="utf-8"))


def box(ax, x, y, w, h, words, fill="white", edge=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=.08", fc=fill, ec=edge, lw=.8))
    ax.text(x + w / 2, y + h / 2, words, ha="center", va="center", fontsize=7.5, color=INK, linespacing=1.25)


def arrow(ax, start, end):
    ax.annotate("", end, start, arrowprops={"arrowstyle": "-|>", "lw": .9, "color": INK, "shrinkA": 1, "shrinkB": 1})


def design(path):
    """The parts of the tool above, and the experiment that judges them below."""
    fig, ax = plt.subplots(figsize=(7.0, 1.95))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 3.9)
    ax.axis("off")
    top = [(0, "Folder\non disk"), (2.45, "Scanner\nlstat only"), (4.9, "Access logic\nwhole path"),
           (7.35, "Rules\nR1 to R8"), (9.8, "Explanation\nand fix"), (12.25, "Terminal, file\nor map")]
    for i, (x, words) in enumerate(top):
        box(ax, x, 2.6, 1.75, 1, words, "#e4effb" if 0 < i < 5 else "white")
        if i:
            arrow(ax, (x - .7, 3.1), (x, 3.1))
    box(ax, 2.45, .35, 1.75, 1, "Random tree\n30,000 files")
    box(ax, 4.9, .35, 1.75, 1, "Compare")
    box(ax, 7.35, .35, 1.75, 1, "Linux kernel\nreal attempts", "#fde9df")
    arrow(ax, (3.33, 1.35), (3.33, 2.6))
    arrow(ax, (5.78, 2.6), (5.78, 1.35))
    arrow(ax, (7.35, .85), (6.65, .85))
    ax.plot([3.33, 3.33, 8.23], [.35, .1, .1], color=INK, lw=.9)
    arrow(ax, (8.23, .08), (8.23, .35))
    ax.text(5.9, 1.97, "predictions", fontsize=7, color=SOFT, va="center")
    save(fig, path)


def stranger(path):
    """What a stranger can really do, and what the mode alone suggests."""
    a1 = load("a1")["totals"]
    actions = ("read", "write", "run", "delete")
    real = [a1["permguard"]["stranger"][a]["kernel_yes"] for a in actions]
    mode = [a1["mode_only"]["stranger"][a]["said_yes"] for a in actions]
    fig, ax = plt.subplots(figsize=(3.45, 2.1))
    for i in range(4):
        ax.bar(i + .2, real[i], .36, color=BLUE, label="Kernel, and Pathlight" if not i else None)
        ax.text(i + .2, real[i] + 250, f"{real[i]:,}", ha="center", fontsize=7)
        if actions[i] == "delete":
            ax.text(i - .26, 250, "no\nanswer", ha="center", fontsize=7, color=SOFT)
        else:
            ax.bar(i - .2, mode[i], .36, color=ORANGE, hatch="////", ec="white", lw=0,
                   label="Mode bits only" if not i else None)
            ax.text(i - .2, mode[i] + 250, f"{mode[i]:,}", ha="center", fontsize=7)
    ax.set_xticks(range(4), ["Read", "Change", "Run", "Delete"])
    ax.set_ylim(0, 19500)
    ax.yaxis.set_major_formatter("{x:,.0f}")
    ax.set_ylabel("Files, of 30,000")
    ax.grid(axis="y", color=GRID, lw=.5)
    ax.set_axisbelow(True)
    ax.tick_params(length=2)
    ax.legend(*[list(reversed(x)) for x in ax.get_legend_handles_labels()], frameon=False, ncol=2, loc="upper center",
              fontsize=7.5, columnspacing=1.2, handlelength=1.4)
    save(fig, path)


def save(fig, path):
    fig.savefig(path, dpi=400, bbox_inches="tight", pad_inches=.03)
    plt.close(fig)


def draw_all():
    design(HERE / "fig1.png")
    stranger(HERE / "fig3.png")
    Image.open(HERE.parent / "site" / "app.webp").convert("RGB").save(HERE / "fig2.png", dpi=(400, 400))


if __name__ == "__main__":
    draw_all()
