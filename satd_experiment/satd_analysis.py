"""Riadený a neriadený self-admitted technical debt (SATD) v reálnych projektoch.

Self-admitted technical debt je dlh, ktorý vývojár sám priznal komentárom ``TODO``,
``FIXME``, ``HACK`` alebo ``XXX``. Skript ho rozdelí na dve skupiny:

* riadený   - komentár má vlastníka alebo odkaz na issue, napr. ``TODO(meno)``,
              ``TODO(#1234)``, ``see #1234`` alebo URL na issue,
* neriadený - holý komentár, napr. ``// TODO: fix later``.

Analýza prejde celú hlavnú líniu (first-parent) projektov Prometheus a grpc-go,
sleduje každý SATD komentár od pridania po odstránenie a meria:

1. životnosť dlhu (Kaplan-Meierova krivka prežitia, log-rank test),
2. "úrok": opravné commity na súbor a mesiac v súboroch s riadeným dlhom,
   neriadeným dlhom a bez dlhu.

Analýza je statická: číta iba výstup ``git log`` a z cudzieho repozitára nič nespúšťa.
Merajú sa produkčné Go súbory (bez testov, vendor/, testdata/ a generovaného *.pb.go).
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DEFAULT_EXTERNAL = HERE / "external"
DEFAULT_OUTPUT = HERE / "outputs"

PROJECTS = {
    "prometheus": "https://github.com/prometheus/prometheus.git",
    "grpc-go": "https://github.com/grpc/grpc-go.git",
}

PATHSPEC = [
    ":(glob)**/*.go",
    ":(exclude,glob)**/*_test.go",
    ":(exclude,glob)**/*.pb.go",
    ":(exclude,glob)**/vendor/**",
    ":(exclude,glob)**/testdata/**",
]

SATD_RE = re.compile(r"//.*?\b(TODO|FIXME|HACK|XXX)\b")
OWNER_RE = re.compile(r"\b(?:TODO|FIXME|HACK|XXX)\(\s*@?[A-Za-z#0-9][^)]*\)")
ISSUE_RE = re.compile(r"#\d{2,}|/issues/\d+|/pull/\d+")
FIX_RE = re.compile(r"\b(fix|fixes|fixed|fixing|bug|bugs|bugfix)\b", re.IGNORECASE)

COMMIT_START, MESSAGE_END = "\x01", "\x03"
REMOVAL_COMMENT, REMOVAL_FILE = "komentár odstránený", "súbor zmazaný"

# Scenáre prežitia: (názov, čo sa počíta ako odstránenie dlhu, dlh pridaný od dátumu).
# Obdobie od 2017 vylučuje ranú fázu vývoja, keď sa kód často prepisoval (napr. Prometheus
# pred verziou 2.0). Hranica bola zvolená až po prvom behu, preto ide o test robustnosti.
SCENARIOS = [
    ("celá história", (REMOVAL_COMMENT, REMOVAL_FILE), None),
    ("bez zmazaných súborov", (REMOVAL_COMMENT,), None),
    ("od 2017", (REMOVAL_COMMENT, REMOVAL_FILE), "2017-01-01"),
]


def classify(line: str) -> str:
    """Riadený = má vlastníka alebo odkaz na issue; inak neriadený."""

    comment = line[line.index("//"):]
    return "riadený" if OWNER_RE.search(comment) or ISSUE_RE.search(comment) else "neriadený"


def satd_text(line: str) -> str | None:
    """Normalizovaný text SATD komentára, alebo None, ak riadok SATD neobsahuje."""

    if not SATD_RE.search(line):
        return None
    return " ".join(line[line.index("//"):].split())


def is_fix(message: str) -> bool:
    return bool(FIX_RE.search(message))


@dataclass
class Instance:
    ident: int
    text: str
    group: str
    path: str
    added: datetime
    added_commit: str
    removed: datetime | None = None
    removed_commit: str | None = None
    removal_kind: str | None = None
    edited: bool = False


@dataclass
class Commit:
    sha: str
    when: datetime
    message: str
    removed: list[tuple[str, str]] = field(default_factory=list)  # (cesta, text)
    added: list[tuple[str, str]] = field(default_factory=list)
    renames: list[tuple[str, str]] = field(default_factory=list)
    created: set[str] = field(default_factory=set)
    deleted: set[str] = field(default_factory=set)
    line_delta: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    touched: set[str] = field(default_factory=set)


def parse_log(lines) -> "iter[Commit]":
    """Parsuje ``git log -p --unified=0`` s formátom COMMIT_START...MESSAGE_END."""

    commit: Commit | None = None
    message: list[str] | None = None
    old_path = new_path = None
    rename_from = None
    in_hunk = False

    for raw in lines:
        line = raw.rstrip("\n")
        if line.startswith(COMMIT_START):
            if commit:
                yield commit
            sha, when, first = line[1:].split(" ", 2)
            commit = Commit(sha=sha, when=datetime.fromisoformat(when), message="")
            message = [first]
            if MESSAGE_END in first:
                commit.message = first.split(MESSAGE_END)[0]
                message = None
            continue
        if commit is None:
            continue
        if message is not None:
            if MESSAGE_END in line:
                message.append(line.split(MESSAGE_END)[0])
                commit.message = "\n".join(message)
                message = None
            else:
                message.append(line)
            continue
        if line.startswith("diff --git "):
            in_hunk = False
            parts = line.split(" b/", 1)
            old_path = parts[0][len("diff --git a/"):]
            new_path = parts[1] if len(parts) > 1 else old_path
            commit.touched.add(new_path)
            continue
        if not in_hunk:
            if line.startswith("new file mode"):
                commit.created.add(new_path)
            elif line.startswith("deleted file mode"):
                commit.deleted.add(old_path)
            elif line.startswith("rename from "):
                rename_from = line[len("rename from "):]
            elif line.startswith("rename to "):
                commit.renames.append((rename_from, line[len("rename to "):]))
            elif line.startswith("@@"):
                in_hunk = True
            continue
        if line.startswith("@@"):
            continue
        if line.startswith("+"):
            commit.line_delta[new_path] += 1
            text = satd_text(line[1:])
            if text:
                commit.added.append((new_path, text))
        elif line.startswith("-"):
            # Po premenovaní patrí riadok súboru pod novou cestou (pri zmazaní je cesta rovnaká).
            commit.line_delta[new_path] -= 1
            text = satd_text(line[1:])
            if text:
                commit.removed.append((new_path, text))
    if commit:
        yield commit


class Tracker:
    """Sleduje SATD inštancie a stav súborov naprieč commitmi."""

    def __init__(self) -> None:
        self.instances: list[Instance] = []
        self.open: dict[str, list[Instance]] = defaultdict(list)  # cesta -> otvorené
        self.lines: dict[str, int] = {}

    def _take(self, path: str, text: str) -> Instance | None:
        for candidates in (self.open.get(path, []),
                           [i for items in self.open.values() for i in items]):
            for inst in candidates:
                if inst.text == text:
                    self.open[inst.path].remove(inst)
                    return inst
        return None

    def apply(self, commit: Commit) -> None:
        for old, new in commit.renames:
            if old in self.open:
                for inst in self.open.pop(old):
                    inst.path = new
                    self.open[new].append(inst)
            if old in self.lines:
                self.lines[new] = self.lines.pop(old)
        for path in commit.created:
            self.lines.setdefault(path, 0)
        for path, delta in commit.line_delta.items():
            if path in self.lines or delta > 0:
                self.lines[path] = self.lines.get(path, 0) + delta

        removed, added = list(commit.removed), list(commit.added)
        # 1) Rovnaký text odstránený aj pridaný = presun (aj medzi súbormi), dlh trvá.
        for item in list(removed):
            match = next((a for a in added if a[1] == item[1]), None)
            if match:
                inst = self._take(item[0], item[1])
                removed.remove(item)
                added.remove(match)
                if inst:
                    inst.path = match[0]
                    self.open[match[0]].append(inst)
        # 2) V rovnakom súbore upravený text komentára = ten istý dlh (pôvodná skupina).
        for item in list(removed):
            match = next((a for a in added if a[0] == item[0]), None)
            if match:
                inst = self._take(item[0], item[1])
                removed.remove(item)
                added.remove(match)
                if inst:
                    inst.text, inst.edited = match[1], True
                    self.open[match[0]].append(inst)
        # 3) Zvyšok odstránených = splatený (alebo zmazaný so súborom).
        for path, text in removed:
            inst = self._take(path, text)
            if inst:
                inst.removed, inst.removed_commit = commit.when, commit.sha[:10]
                inst.removal_kind = REMOVAL_FILE if path in commit.deleted else REMOVAL_COMMENT
        # 4) Zvyšok pridaných = nový dlh.
        for path, text in added:
            inst = Instance(len(self.instances), text, classify(text), path,
                            commit.when, commit.sha[:10])
            self.instances.append(inst)
            self.open[path].append(inst)

        for path in commit.deleted:
            self.lines.pop(path, None)
            for inst in self.open.pop(path, []):  # nemalo by nastať, poistka
                inst.removed, inst.removed_commit = commit.when, commit.sha[:10]
                inst.removal_kind = REMOVAL_FILE

    def file_groups(self) -> dict[str, str]:
        """Stav súborov: neriadený > riadený > bez SATD."""

        groups = {}
        for path in self.lines:
            kinds = {inst.group for inst in self.open.get(path, [])}
            groups[path] = ("neriadený" if "neriadený" in kinds
                            else "riadený" if kinds else "bez SATD")
        return groups


def ensure_repo(name: str, external: Path) -> Path:
    repo = external / f"{name}.git"
    if not repo.exists():
        external.mkdir(parents=True, exist_ok=True)
        print(f"Klonujem {PROJECTS[name]} ...")
        subprocess.run(["git", "clone", "--bare", "--quiet", PROJECTS[name], str(repo)], check=True)
    return repo


def run_history(repo: Path) -> tuple[Tracker, pd.DataFrame, datetime]:
    cmd = ["git", "-C", str(repo), "log", "--reverse", "--first-parent",
           "--diff-merges=first-parent", "-M", "-p", "--unified=0", "--no-color",
           "--no-ext-diff", f"--format={COMMIT_START}%H %cI %B{MESSAGE_END}", "HEAD",
           "--", *PATHSPEC]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, errors="replace")
    tracker = Tracker()
    exposure: dict[tuple[str, str], dict[str, float]] = {}
    snapshot: dict[str, str] = {}
    lines_at: dict[str, int] = {}
    month = None
    last = None
    assert proc.stdout
    for count, commit in enumerate(parse_log(proc.stdout), 1):
        current = commit.when.strftime("%Y-%m")
        if current != month:
            # Snímka na začiatku mesiaca: skupina a veľkosť každého súboru.
            month = current
            snapshot = tracker.file_groups()
            lines_at = dict(tracker.lines)
            for path, group in snapshot.items():
                cell = exposure.setdefault((month, group), defaultdict(float))
                cell["file_months"] += 1
                cell["kloc_months"] += max(lines_at.get(path, 0), 0) / 1000
        fix = is_fix(commit.message)
        for path in commit.touched:
            group = snapshot.get(path)
            if group is None:
                continue
            cell = exposure[(month, group)]
            cell["changes"] += 1
            if fix:
                cell["fix_changes"] += 1
        tracker.apply(commit)
        last = commit.when
        if count % 500 == 0:
            print(f"\r{count} commitov, {len(tracker.instances)} SATD", end="", flush=True)
    proc.wait()
    print()
    rows = [{"month": m, "group": g, **values} for (m, g), values in exposure.items()]
    return tracker, pd.DataFrame(rows), last


def head_satd_count(repo: Path) -> int:
    out = subprocess.run(["git", "-C", str(repo), "grep", "-h", "-I", "-E", r"//", "HEAD",
                          "--", *PATHSPEC], capture_output=True, text=True).stdout
    return sum(1 for line in out.splitlines() if satd_text(line))


def kaplan_meier(durations: list[float], events: list[bool]) -> pd.DataFrame:
    """Kaplan-Meierov odhad S(t); t v dňoch."""

    frame = pd.DataFrame({"t": durations, "e": events}).sort_values("t")
    at_risk, survival, rows = len(frame), 1.0, [(0.0, 1.0)]
    for t, group in frame.groupby("t", sort=True):
        deaths = int(group["e"].sum())
        if deaths:
            survival *= 1 - deaths / at_risk
            rows.append((float(t), survival))
        at_risk -= len(group)
    return pd.DataFrame(rows, columns=["days", "survival"])


def survival_at(curve: pd.DataFrame, days: float) -> float:
    return float(curve.loc[curve["days"] <= days, "survival"].iloc[-1])


def median_survival(curve: pd.DataFrame) -> float | None:
    below = curve.loc[curve["survival"] <= 0.5, "days"]
    return float(below.iloc[0]) if len(below) else None


def logrank(d1: list[float], e1: list[bool], d2: list[float], e2: list[bool]) -> tuple[float, float]:
    """Log-rank test dvoch skupín: (chi^2, p) pre 1 stupeň voľnosti."""

    times = sorted({t for t, e in zip(d1 + d2, e1 + e2) if e})
    a = pd.Series(d1)
    b = pd.Series(d2)
    ea = pd.Series(e1)
    eb = pd.Series(e2)
    observed = expected = variance = 0.0
    for t in times:
        n1, n2 = int((a >= t).sum()), int((b >= t).sum())
        o1 = int(((a == t) & ea).sum())
        o = o1 + int(((b == t) & eb).sum())
        n = n1 + n2
        if n < 2:
            continue
        observed += o1
        expected += o * n1 / n
        variance += o * (n1 / n) * (n2 / n) * (n - o) / (n - 1)
    chi2 = (observed - expected) ** 2 / variance if variance else 0.0
    return chi2, math.erfc(math.sqrt(chi2 / 2))


def rate_ratio(a_events: float, a_exposure: float, b_events: float,
               b_exposure: float) -> tuple[float, float, float]:
    """Pomer frekvencií a 95 % interval spoľahlivosti (log-normálna aproximácia)."""

    ratio = (a_events / a_exposure) / (b_events / b_exposure)
    se = math.sqrt(1 / a_events + 1 / b_events)
    return ratio, ratio * math.exp(-1.96 * se), ratio * math.exp(1.96 * se)


def analyse(name: str, repo: Path, output: Path) -> dict[str, object]:
    print(f"== {name}")
    tracker, exposure, end = run_history(repo)
    instances = pd.DataFrame([vars(i) for i in tracker.instances])
    instances["censored"] = instances["removed"].isna()
    added = pd.to_datetime(instances["added"], utc=True)
    removed = pd.to_datetime(instances["removed"], utc=True).fillna(pd.Timestamp(end).tz_convert("UTC"))
    instances["days"] = (removed - added).dt.total_seconds() / 86400
    instances.to_csv(output / f"{name}_satd_instances.csv", index=False)
    exposure.to_csv(output / f"{name}_file_months.csv", index=False)

    summary: dict[str, object] = {"project": name,
                                  "open_tracked": int(instances["censored"].sum()),
                                  "open_head_grep": head_satd_count(repo)}
    curves = []
    for label, event_kind, since in SCENARIOS:
        part_all = instances if since is None else instances[added >= pd.Timestamp(since, tz="UTC")]
        data = {}
        for group in ("riadený", "neriadený"):
            part = part_all[part_all["group"] == group]
            events = part["removal_kind"].isin(event_kind).tolist()
            data[group] = (part["days"].tolist(), events)
            curve = kaplan_meier(*data[group])
            curve["group"], curve["scenario"], curve["project"] = group, label, name
            curves.append(curve)
            median = median_survival(curve)
            summary.update({
                f"[{label}] {group}: pridané": len(part),
                f"[{label}] {group}: odstránené": int(events.count(True)),
                f"[{label}] {group}: medián dní": round(median) if median else None,
                f"[{label}] {group}: prežije 1 rok": round(survival_at(curve, 365), 3),
            })
        chi2, p = logrank(*data["riadený"], *data["neriadený"])
        summary[f"[{label}] log-rank chi2"] = round(chi2, 2)
        summary[f"[{label}] log-rank p"] = round(p, 4)
    pd.concat(curves).to_csv(output / f"{name}_survival.csv", index=False)

    totals = exposure.groupby("group")[["file_months", "kloc_months", "changes", "fix_changes"]].sum()
    for group, row in totals.iterrows():
        summary[f"{group}: opravy / 100 súbor-mesiacov"] = round(100 * row["fix_changes"] / row["file_months"], 2)
        summary[f"{group}: opravy / KLOC-mesiac"] = round(row["fix_changes"] / row["kloc_months"], 3)
    for group in ("riadený", "neriadený"):
        ratio, low, high = rate_ratio(totals.loc[group, "fix_changes"], totals.loc[group, "kloc_months"],
                                      totals.loc["bez SATD", "fix_changes"], totals.loc["bez SATD", "kloc_months"])
        summary[f"{group} vs bez SATD: pomer opráv na KLOC"] = f"{ratio:.2f} [{low:.2f}; {high:.2f}]"
    ratio, low, high = rate_ratio(totals.loc["neriadený", "fix_changes"], totals.loc["neriadený", "kloc_months"],
                                  totals.loc["riadený", "fix_changes"], totals.loc["riadený", "kloc_months"])
    summary["neriadený vs riadený: pomer opráv na KLOC"] = f"{ratio:.2f} [{low:.2f}; {high:.2f}]"
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--projects", nargs="+", default=list(PROJECTS), choices=list(PROJECTS))
    parser.add_argument("--external", type=Path, default=DEFAULT_EXTERNAL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    summaries = [analyse(name, ensure_repo(name, args.external), args.output_dir)
                 for name in args.projects]
    table = pd.DataFrame(summaries).set_index("project").T
    table.to_csv(args.output_dir / "satd_summary.csv")
    with pd.option_context("display.max_rows", None, "display.width", 160):
        print(table.to_string())
    print(f"\nVýstupy uložené do: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
