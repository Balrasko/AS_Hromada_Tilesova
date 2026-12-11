"""Meranie architektonického driftu v reálnom projekte JabRef.

Skript prechádza históriu vetvy ``main`` po mesiacoch a pre každý vzorkovaný commit
spočíta importy, ktoré porušujú vrstvovú architektúru zdokumentovanú v projekte:

    gui --> logic --> model        (model nesmie závisieť od logic ani gui,
                                    logic nesmie závisieť od gui ani od GUI frameworkov)

Zdroj pravidiel: https://devdocs.jabref.org/getting-into-the-code/high-level-documentation

Analýza je statická: číta iba zdrojové súbory cez ``git cat-file`` a z cudzieho
repozitára nič nespúšťa. Závislosť sa určuje podľa ``import`` riadkov, takže plne
kvalifikované použitia tried bez importu nie sú zachytené (konzervatívny odhad).
"""

from __future__ import annotations

import argparse
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DEFAULT_REPO = HERE / "external" / "jabref.git"
DEFAULT_OUTPUT = HERE / "outputs"
REPO_URL = "https://github.com/JabRef/jabref.git"

ROOT_PACKAGES = ("org.jabref.", "net.sf.jabref.")
LAYERS = ("gui", "logic", "model")

# Pravidlo: (zdrojová vrstva, cieľ). Cieľ je vrstva JabRef alebo GUI framework.
RULES = {
    "model -> logic": ("model", "logic"),
    "model -> gui": ("model", "gui"),
    "logic -> gui": ("logic", "gui"),
    "model -> GUI framework": ("model", "framework"),
    "logic -> GUI framework": ("logic", "framework"),
}
# GUI frameworky; výnimky zodpovedajú výnimkám v architektonických testoch JabRef
# (dátové štruktúry JavaFX a geometria AWT nie sú používateľské rozhranie).
FRAMEWORK_PREFIXES = ("javax.swing.", "java.awt.", "javafx.")
FRAMEWORK_EXCEPTIONS = (
    "java.awt.geom.",
    "javafx.collections.",
    "javafx.beans.",
    "javafx.scene.paint.Color",
    "javafx.util.Pair",
)
# Triedy s touto anotáciou majú výnimku schválenú tímom (ADR 0015/0017 pre model -> logic).
APPROVAL_ANNOTATIONS = {
    "model -> logic": ("AllowedToUseLogic",),
    "model -> GUI framework": ("AllowedToUseSwing", "AllowedToUseAwt"),
    "logic -> GUI framework": ("AllowedToUseSwing", "AllowedToUseAwt"),
}

# Kedy JabRef automaticky vynucoval zákaz závislostí logic/model -> gui.
# Overené v histórii repozitára (hash commitu na vetve main).
ENFORCEMENT_EVENTS = [
    ("2015-10-13", "4a12495e5e", True,
     "Prvý architektonický test: logic a model nesmú importovať gui, Swing ani AWT"),
    ("2020-09-02", "1b35f8cb00", False,
     "Prechod na ArchUnit; pravidlo vrstiev označené @ArchIgnore („Fails currently“), "
     "model -> logic povolené anotáciou @AllowedToUseLogic"),
    ("2024-09-15", "7c958e7dd0", True,
     "„Fix architecture gui/logic“: refactoring 572 súborov a opätovné zapnutie pravidla vrstiev"),
    ("2025-04-27", "518f61f4fc", True,
     "Rozdelenie na moduly jablib/jabgui: logika nemôže importovať GUI už pri kompilácii"),
]

PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)\s*;", re.MULTILINE)
ANNOTATION_RE = re.compile(r"@(AllowedToUse\w+)")
ARCH_TEST_RE = re.compile(r"ArchitectureTests?\.java$")


@dataclass(frozen=True)
class ParsedFile:
    layer: str | None
    imports: tuple[str, ...]
    annotations: frozenset[str]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def ensure_repo(repo: Path) -> None:
    if repo.exists():
        return
    repo.parent.mkdir(parents=True, exist_ok=True)
    print(f"Klonujem {REPO_URL} do {repo} ...")
    subprocess.run(["git", "clone", "--bare", "--quiet", REPO_URL, str(repo)], check=True)


def layer_of(package: str) -> str | None:
    for root in ROOT_PACKAGES:
        if package.startswith(root) or package + "." == root:
            rest = package[len(root):]
            return rest.split(".", 1)[0] or None
    return None


def target_of(imported: str) -> str | None:
    if imported.startswith(FRAMEWORK_PREFIXES) and not imported.startswith(FRAMEWORK_EXCEPTIONS):
        return "framework"
    return layer_of(imported)


def is_main_source(path: str) -> bool:
    return (
        path.endswith(".java")
        and "/test/" not in path
        and "src/main/java/" in path
    )


def monthly_samples(repo: Path, branch: str, start: date) -> list[tuple[str, str, str]]:
    """Posledný commit (first-parent) každého mesiaca: (mesiac, hash, dátum)."""

    log = git(repo, "log", "--first-parent", branch, "--format=%H %cs", f"--since={start}")
    samples: dict[str, tuple[str, str]] = {}
    for line in log.splitlines():  # od najnovšieho, preto zapíšeme iba prvý výskyt
        sha, day = line.split()
        samples.setdefault(day[:7], (sha, day))
    return [(month, sha, day) for month, (sha, day) in sorted(samples.items())]


class BlobReader:
    """Číta blob objekty cez jeden proces ``git cat-file --batch`` s cache."""

    def __init__(self, repo: Path):
        self.proc = subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        self.cache: dict[str, ParsedFile] = {}

    def parsed(self, sha: str) -> ParsedFile:
        if sha not in self.cache:
            assert self.proc.stdin and self.proc.stdout
            self.proc.stdin.write(f"{sha}\n".encode())
            self.proc.stdin.flush()
            size = int(self.proc.stdout.readline().split()[2])
            text = self.proc.stdout.read(size + 1)[:-1].decode("utf-8", errors="replace")
            package = PACKAGE_RE.search(text)
            self.cache[sha] = ParsedFile(
                layer=layer_of(package.group(1)) if package else None,
                imports=tuple(IMPORT_RE.findall(text)),
                annotations=frozenset(ANNOTATION_RE.findall(text)),
            )
        return self.cache[sha]

    def close(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.wait()


def measure_commit(repo: Path, reader: BlobReader, sha: str) -> dict[str, int | bool]:
    tree = git(repo, "ls-tree", "-r", sha)
    files_per_layer: Counter[str] = Counter()
    violations: Counter[str] = Counter()
    approved: Counter[str] = Counter()
    violating_files: Counter[str] = Counter()
    internal_imports = 0
    cross_layer_imports = 0
    arch_test_present = False

    for line in tree.splitlines():
        meta, path = line.split("\t", 1)
        if ARCH_TEST_RE.search(path) and "/test/" in path:
            arch_test_present = True
        if not is_main_source(path):
            continue
        parsed = reader.parsed(meta.split()[2])
        source = parsed.layer
        if source is None:
            continue
        files_per_layer[source] += 1
        broken_here: set[str] = set()
        for imported in parsed.imports:
            target = target_of(imported)
            if target is None:
                continue
            if target != "framework":
                internal_imports += 1
                if target != source and source in LAYERS and target in LAYERS:
                    cross_layer_imports += 1
            for rule, (rule_source, rule_target) in RULES.items():
                if source == rule_source and target == rule_target:
                    violations[rule] += 1
                    broken_here.add(rule)
                    if parsed.annotations & set(APPROVAL_ANNOTATIONS.get(rule, ())):
                        approved[rule] += 1
        for rule in broken_here:
            violating_files[rule] += 1

    row: dict[str, int | bool] = {
        "arch_test_present": arch_test_present,
        "java_files": sum(files_per_layer.values()),
        **{f"files_{layer}": files_per_layer[layer] for layer in LAYERS},
        "internal_imports": internal_imports,
        "cross_layer_imports": cross_layer_imports,
    }
    for rule in RULES:
        row[f"violations: {rule}"] = violations[rule]
        row[f"approved: {rule}"] = approved[rule]
        row[f"violating files: {rule}"] = violating_files[rule]
    row["violations_total"] = sum(violations.values())
    row["approved_total"] = sum(approved.values())
    row["unapproved_total"] = row["violations_total"] - row["approved_total"]
    row["violating_files_total"] = sum(violating_files.values())
    return row


def layer_rule_enforced(day: str) -> bool:
    """Bol v daný deň vynucovaný zákaz logic/model -> gui?"""

    state = False
    for event_day, _, enforced, _ in ENFORCEMENT_EVENTS:
        if day >= event_day:
            state = enforced
    return state


def run_analysis(repo: Path, branch: str, start: date) -> pd.DataFrame:
    reader = BlobReader(repo)
    rows = []
    try:
        samples = monthly_samples(repo, branch, start)
        for index, (month, sha, day) in enumerate(samples, 1):
            rows.append({"month": month, "commit": sha[:10], "date": day,
                         **measure_commit(repo, reader, sha)})
            print(f"\r{index}/{len(samples)} {month}", end="", flush=True)
        print()
    finally:
        reader.close()
    frame = pd.DataFrame(rows)
    frame["layer_rule_enforced"] = frame["date"].map(layer_rule_enforced)
    # Drift index: porušenia na 1000 importov medzi vrstvami gui/logic/model.
    frame["drift_index"] = 1000 * frame["violations_total"] / frame["cross_layer_imports"].where(
        frame["cross_layer_imports"] > 0
    )
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--branch", default="main")
    parser.add_argument("--since", type=date.fromisoformat, default=date(2014, 1, 1))
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    ensure_repo(args.repo)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    frame = run_analysis(args.repo, args.branch, args.since)
    frame.to_csv(args.output_dir / "jabref_monthly_violations.csv", index=False)
    pd.DataFrame(ENFORCEMENT_EVENTS, columns=["date", "commit", "layer_rule_enforced", "event"]).to_csv(
        args.output_dir / "jabref_enforcement_events.csv", index=False
    )

    columns = ["month", "layer_rule_enforced", "java_files", "violations: logic -> gui",
               "violations: model -> gui", "violations: model -> logic",
               "approved: model -> logic", "unapproved_total", "drift_index"]
    with pd.option_context("display.max_rows", None, "display.width", 160):
        print(frame[columns].round(1).to_string(index=False))
    print(f"\nVýstupy uložené do: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
