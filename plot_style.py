"""Spoločný štýl grafov k obom esejam (simulácie technického dlhu aj architektonického driftu).

Grafy sú kompaktné a bez nadpisov, 300 DPI, s desatinnou čiarkou. Matplotlib backend
a ``MPLCONFIGDIR`` nastavuje skript, ktorý modul importuje.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

WHITE = "#ffffff"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#8a8985"
GRID = "#e6e5e0"
DPI = 300

SINGLE = (3.4, 2.6)  # polovica šírky A4 (dva grafy vedľa seba)
WIDE = (6.4, 2.8)  # celá šírka A4


def _style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": WHITE,
            "axes.facecolor": WHITE,
            "savefig.facecolor": WHITE,
            "axes.edgecolor": INK_MUTED,
            "axes.labelcolor": INK_SECONDARY,
            "axes.labelsize": 8,
            "axes.titlesize": 8.5,
            "axes.titlecolor": INK,
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "xtick.color": INK_SECONDARY,
            "ytick.color": INK_SECONDARY,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "legend.fontsize": 7.5,
            "legend.frameon": False,
            "font.size": 8,
            "lines.linewidth": 1.6,
        }
    )


COMMA_AXIS = FuncFormatter(lambda v, _: f"{round(v, 2):g}".replace(".", ","))


def _save(fig: plt.Figure, path: Path) -> None:
    fig.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
