"""Grafy k meraniu driftu v JabRef (vstup: výstupy z jabref_drift_analysis.py).

Štýl zodpovedá grafom k simulácii: bez nadpisov, 300 DPI, desatinná čiarka.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(HERE.parent / ".matplotlib-cache"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch

INK_SECONDARY = "#52514e"
INK_MUTED = "#8a8985"
GRID = "#e6e5e0"
ENFORCED_FILL = "#e3f1ea"
COLORS = {
    "logic -> gui": "#eb6834",
    "model -> gui": "#e34948",
    "model -> logic": "#2a78d6",
    "GUI framework": "#eda100",
}
WIDE = (6.4, 2.9)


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


def _shade_enforcement(ax, frame: pd.DataFrame) -> None:
    enforced = frame["layer_rule_enforced"].to_numpy()
    dates = frame["date"].to_numpy()
    start = None
    for i, flag in enumerate(enforced):
        if flag and start is None:
            start = dates[i]
        if start is not None and (not flag or i == len(enforced) - 1):
            ax.axvspan(start, dates[i], color=ENFORCED_FILL, linewidth=0, zorder=0)
            start = None


def plot_violations(frame: pd.DataFrame, path: Path) -> None:
    frame = frame[frame["date"] >= "2015-06-01"]
    unapproved = {
        "logic -> gui": frame["violations: logic -> gui"],
        "model -> gui": frame["violations: model -> gui"],
        "model -> logic": frame["violations: model -> logic"] - frame["approved: model -> logic"],
        "GUI framework": (
            frame["violations: logic -> GUI framework"] + frame["violations: model -> GUI framework"]
            - frame["approved: logic -> GUI framework"] - frame["approved: model -> GUI framework"]
        ),
    }
    labels = {
        "logic -> gui": "logic → gui",
        "model -> gui": "model → gui",
        "model -> logic": "model → logic (bez výnimky)",
        "GUI framework": "logic/model → Swing/AWT/JavaFX",
    }

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=WIDE, gridspec_kw={"width_ratios": [1.6, 1]})
    _shade_enforcement(ax, frame)
    ax.stackplot(frame["date"], *unapproved.values(), colors=[COLORS[k] for k in unapproved],
                 labels=[labels[k] for k in unapproved], linewidth=0, zorder=3)
    ax.set_title("Neschválené porušenia (importy)")
    ax.set_ylim(bottom=0)
    handles, names = ax.get_legend_handles_labels()
    handles.append(Patch(color=ENFORCED_FILL))
    names.append("pravidlo vrstiev vynucované")
    ax.legend(handles, names, loc="upper left")

    _shade_enforcement(ax2, frame)
    ax2.plot(frame["date"], frame["approved: model -> logic"], color=COLORS["model -> logic"])
    ax2.set_title("Schválené výnimky model → logic")
    ax2.set_ylim(bottom=0)

    for axis in (ax, ax2):
        axis.set_axisbelow(True)
        axis.xaxis.set_major_locator(mdates.YearLocator(2))
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.tight_layout(w_pad=2)
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "outputs" / "jabref_monthly_violations.csv")
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    _style()
    frame = pd.read_csv(args.input, parse_dates=["date"])
    plot_violations(frame, args.output_dir / "jabref_porusenia.png")
    print(f"Graf uložený do: {(args.output_dir / 'jabref_porusenia.png').resolve()}")


if __name__ == "__main__":
    main()
