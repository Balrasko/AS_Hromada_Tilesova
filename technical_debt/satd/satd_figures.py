"""Grafy k SATD experimentu (vstup: výstupy zo satd_analysis.py).

Štýl zodpovedá ostatným grafom k esejam: bez nadpisov obrázka, 300 DPI, desatinná čiarka.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(HERE.parent / ".matplotlib-cache"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

INK_SECONDARY = "#52514e"
INK_MUTED = "#8a8985"
GRID = "#e6e5e0"
COLORS = {"riadený": "#2a78d6", "neriadený": "#eb6834", "bez SATD": "#a3a29d"}
LABELS = {"riadený": "riadený (vlastník / issue)", "neriadený": "neriadený (holé TODO)",
          "bez SATD": "bez SATD"}
PROJECTS = ("prometheus", "grpc-go")
TITLES = {"prometheus": "Prometheus", "grpc-go": "grpc-go"}
WIDE = (6.4, 2.6)
COMMA = FuncFormatter(lambda value, _: f"{value:g}".replace(".", ","))


def _style() -> None:
    plt.rcParams.update({
        "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff",
        "axes.edgecolor": INK_MUTED, "axes.labelcolor": INK_SECONDARY, "axes.labelsize": 8,
        "axes.titlesize": 8.5, "axes.titlelocation": "left",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "xtick.color": INK_SECONDARY, "ytick.color": INK_SECONDARY,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
        "legend.fontsize": 7, "legend.frameon": False, "font.size": 8, "lines.linewidth": 1.6,
    })


def plot_survival(input_dir: Path, path: Path, scenario: str) -> None:
    fig, axes = plt.subplots(1, 2, figsize=WIDE, sharey=True)
    for ax, project in zip(axes, PROJECTS):
        curves = pd.read_csv(input_dir / f"{project}_survival.csv")
        curves = curves[curves["scenario"] == scenario]
        for group in ("riadený", "neriadený"):
            curve = curves[curves["group"] == group]
            ax.step(curve["days"] / 365, curve["survival"], where="post",
                    color=COLORS[group], label=LABELS[group])
        ax.axhline(0.5, color=INK_MUTED, linewidth=0.6, linestyle=":")
        ax.set_title(TITLES[project])
        ax.set_xlabel("Roky od pridania komentára")
        ax.set_xlim(0, 6)
        ax.set_ylim(0, 1.02)
        ax.xaxis.set_major_formatter(COMMA)
        ax.yaxis.set_major_formatter(COMMA)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Podiel dlhu, ktorý ešte trvá")
    axes[0].legend(loc="upper right")
    fig.tight_layout(w_pad=2)
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def plot_survival_both(input_dir: Path, path: Path) -> None:
    """Celá história (plná čiara) a dlh pridaný od 2017 (prerušovaná) rovnocenne vedľa seba."""

    styles = {"celá história": "-", "od 2017": "--"}
    fig, axes = plt.subplots(1, 2, figsize=WIDE, sharey=True)
    for ax, project in zip(axes, PROJECTS):
        curves = pd.read_csv(input_dir / f"{project}_survival.csv")
        for scenario, style in styles.items():
            for group in ("riadený", "neriadený"):
                curve = curves[(curves["scenario"] == scenario) & (curves["group"] == group)]
                ax.step(curve["days"] / 365, curve["survival"], where="post", linestyle=style,
                        color=COLORS[group], label=f"{group}, {scenario}")
        ax.axhline(0.5, color=INK_MUTED, linewidth=0.6, linestyle=":")
        ax.set_title(TITLES[project])
        ax.set_xlabel("Roky od pridania komentára")
        ax.set_xlim(0, 6)
        ax.set_ylim(0, 1.02)
        ax.xaxis.set_major_formatter(COMMA)
        ax.yaxis.set_major_formatter(COMMA)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Podiel dlhu, ktorý ešte trvá")
    axes[1].legend(loc="upper right")
    fig.tight_layout(w_pad=2)
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def plot_fix_rates(input_dir: Path, path: Path) -> None:
    groups = ("bez SATD", "neriadený", "riadený")
    fig, axes = plt.subplots(1, 2, figsize=WIDE)
    for ax, project in zip(axes, PROJECTS):
        months = pd.read_csv(input_dir / f"{project}_file_months.csv")
        totals = months.groupby("group")[["fix_changes", "kloc_months"]].sum()
        rates = totals["fix_changes"] / totals["kloc_months"]
        bars = ax.bar(range(len(groups)), [rates[g] for g in groups],
                      color=[COLORS[g] for g in groups], width=0.6, zorder=3)
        for bar, group in zip(bars, groups):
            ax.annotate(f"{rates[group]:.2f}".replace(".", ","),
                        (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        ha="center", va="bottom", fontsize=7, color=INK_SECONDARY,
                        xytext=(0, 2), textcoords="offset points")
        ax.set_xticks(range(len(groups)), [LABELS[g].split(" (")[0] for g in groups])
        ax.set_title(TITLES[project])
        ax.yaxis.set_major_formatter(COMMA)
        ax.grid(axis="x", visible=False)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Opravné commity na KLOC a mesiac")
    fig.tight_layout(w_pad=2)
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=HERE / "outputs")
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    _style()
    outputs = {
        "satd_prezitie_od_2017.png": lambda p: plot_survival(args.input_dir, p, "od 2017"),
        "satd_prezitie_cela_historia.png": lambda p: plot_survival(args.input_dir, p, "celá história"),
        "satd_opravy.png": lambda p: plot_fix_rates(args.input_dir, p),
        "satd_prezitie_porovnanie.png": lambda p: plot_survival_both(args.input_dir, p),
    }
    for name, draw in outputs.items():
        draw(args.output_dir / name)
        print(f"Graf uložený do: {(args.output_dir / name).resolve()}")


if __name__ == "__main__":
    main()
