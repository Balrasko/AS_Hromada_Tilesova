"""Grafy k experimentu architektonického driftu (esej aj prezentácia).

Štýl zodpovedá ``figures.py``: grafy sú kompaktné a bez nadpisov, v eseji ich nesie
popis obrázka. Všetky hodnoty pochádzajú z hlavného behu (seed 73, 25 iterácií),
ktorý zodpovedá tabuľke v eseji.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from architectural_drift_experiment import (
    STRATEGY_ORDER,
    SimulationConfig,
    create_environment,
    run_experiment,
    run_frequency_sensitivity,
)
# Spoločný štýl grafov je v koreni repozitára (plot_style.py); backend Agg nastavuje
# architectural_drift_experiment.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from plot_style import COMMA_AXIS, INK_MUTED, SINGLE, WHITE, WIDE, _save, _style  # noqa: E402

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

NONE, PERIODIC, GUARDRAILS = STRATEGY_ORDER
COLORS = {NONE: "#eb6834", PERIODIC: "#2a78d6", GUARDRAILS: "#1baf7a"}
LINESTYLES = {NONE: "--", PERIODIC: "-", GUARDRAILS: "-."}
SHORT_LABELS = {
    NONE: "Bez riadenia",
    PERIODIC: "Periodická kontrola",
    GUARDRAILS: "Priebežné kontroly",
}
SENSITIVITY_INTERVALS = (2, 3, 4, 5, 6, 8, 10, 12)


def plot_metric(
    results: pd.DataFrame,
    metric: str,
    ylabel: str,
    path: Path,
    demand: np.ndarray | None = None,
    mark_refactoring: bool = False,
) -> None:
    fig, ax = plt.subplots(figsize=SINGLE)
    if demand is not None:
        ax.plot(np.arange(1, len(demand) + 1), np.cumsum(demand), color=INK_MUTED,
                linewidth=1.0, linestyle=(0, (1.5, 2)), label="Kumulatívny dopyt")
    for name in STRATEGY_ORDER:
        data = results[results["strategy"] == name]
        ax.plot(data["iteration"], data[metric], color=COLORS[name],
                linestyle=LINESTYLES[name], label=SHORT_LABELS[name])
        if mark_refactoring:
            done = data[data["refactoring_performed"]]
            ax.plot(done["iteration"], done[metric], "o", color=COLORS[name], markersize=3.5,
                    markeredgecolor=WHITE, markeredgewidth=0.8, linestyle="none")
    ax.set(xlabel="Iterácia", ylabel=ylabel)
    ax.set_xlim(1, results["iteration"].max())
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(COMMA_AXIS)
    ax.legend(loc="upper left")
    _save(fig, path)


def plot_sensitivity(sensitivity: pd.DataFrame, path: Path) -> None:
    color = COLORS[PERIODIC]
    x = sensitivity["refactor_interval"].astype(str)
    best = sensitivity["average_cost_per_feature"].idxmin()
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=WIDE)

    ax.plot(x, sensitivity["average_cost_per_feature"], "o-", color=color, markersize=4.5,
            markeredgecolor=WHITE, markeredgewidth=1)
    ax.plot(x[best], sensitivity.loc[best, "average_cost_per_feature"], "o", color=COLORS[NONE],
            markersize=6, markeredgecolor=WHITE, markeredgewidth=1)
    ax.set_title("Priemerná cena funkcionality")
    ax.set_xlabel("Refactoring každých N iterácií")
    ax.yaxis.set_major_formatter(COMMA_AXIS)

    ax2.bar(x, sensitivity["final_architecture_debt"], color=color, width=0.7)
    ax2.set_title("Konečný architektonický dlh")
    ax2.set_xlabel("Refactoring každých N iterácií")
    ax2.grid(axis="x", visible=False)
    ax2.set_axisbelow(True)
    ax2.yaxis.set_major_formatter(COMMA_AXIS)
    fig.tight_layout(w_pad=2)
    _save(fig, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=25)
    parser.add_argument("--seed", type=int, default=73)
    parser.add_argument("--output-dir", type=Path, default=Path("figures_architectural_drift"))
    args = parser.parse_args()
    out: Path = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    _style()

    config = SimulationConfig(iterations=args.iterations, seed=args.seed)
    results = run_experiment(config)
    plot_metric(results, "active_architecture_violations", "Aktívne porušenia pravidiel",
                out / "01_porusenia.png", mark_refactoring=True)
    plot_metric(results, "architecture_debt", "Architektonický dlh (jednotky)",
                out / "02_architektonicky_dlh.png", mark_refactoring=True)
    plot_metric(results, "change_cost", "Čas na jednu zmenu", out / "03_cena_zmeny.png")
    plot_metric(results, "delivered_features", "Dodané funkcionality",
                out / "04_dodane_funkcionality.png",
                demand=create_environment(config).feature_demand)

    sensitivity = run_frequency_sensitivity(config, SENSITIVITY_INTERVALS)
    plot_sensitivity(sensitivity, out / "05_citlivost_refactoringu.png")

    print(sensitivity.round(2).to_string(index=False))
    print(f"\nGrafy uložené do: {out.resolve()}")


if __name__ == "__main__":
    main()
