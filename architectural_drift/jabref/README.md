# Architektonický drift v2 – meranie na reálnom projekte (JabRef)

> Experiment k eseji [Architektonický drift](../README.md). Prehľad celého repozitára je v hlavnom [README.md](../../README.md).

Vylepšenie experimentu k eseji **„Architektonický drift, ako zabrániť postupnému rozpadu softvérovej architektúry“**. Pôvodná simulácia ([`../simulation/architectural_drift_experiment.py`](../simulation/README.md)) ilustruje mechanizmus driftu na zvolených parametroch. Tento experiment dopĺňa **empirické meranie**: ako sa vyvíjal počet porušení architektonických pravidiel v reálnom open-source projekte a čo sa stalo, keď sa automatická kontrola pravidiel zapla, vypla a opäť zapla.

## Prečo JabRef

[JabRef](https://github.com/JabRef/jabref) je open-source správca bibliografie v Jave, vyvíjaný od roku 2003.

- **Zamýšľaná architektúra je zdokumentovaná** autormi projektu: `gui → logic → model`; model nesmie závisieť od logic ani gui, logic nesmie závisieť od gui ([High-level documentation](https://devdocs.jabref.org/getting-into-the-code/high-level-documentation)). Pravidlá teda nevymýšľame, preberáme ich.
- **Vynucovanie pravidiel sa v histórii menilo**, čo vytvára prirodzený experiment (tabuľka nižšie).
- **Výnimky sú riadené cez ADR** – model smie používať logic iba v triedach s anotáciou `@AllowedToUseLogic` ([ADR 0017](https://devdocs.jabref.org/decisions/0017-allow-model-access-logic.html)).

## Časová os vynucovania (overené v histórii repozitára)

| Dátum | Commit | Pravidlo vrstiev | Udalosť |
|---|---|---|---|
| 2015-10-13 | `4a12495e5e` | vynucované | Prvý architektonický test: logic a model nesmú importovať gui, Swing ani AWT |
| 2020-09-02 | `1b35f8cb00` | **nevynucované** | Prechod na ArchUnit; pravidlo vrstiev označené `@ArchIgnore // Fails currently`; model → logic povolené anotáciou |
| 2024-09-15 | `7c958e7dd0` | vynucované | „Fix architecture gui/logic“ – refactoring 572 súborov a opätovné zapnutie pravidla |
| 2025-04-27 | `518f61f4fc` | vynucované | Rozdelenie na moduly `jablib`/`jabgui`: logika nemôže importovať GUI už pri kompilácii |

## Metóda

1. Z vetvy `main` sa vyberie posledný commit (first-parent) v každom mesiaci od roku 2014.
2. Pre každý produkčný súbor `src/main/java/**.java` sa podľa `package` určí vrstva (`gui`, `logic`, `model`) a podľa `import` riadkov cieľ každej závislosti.
3. Počítajú sa importy porušujúce pravidlá `model → logic`, `model → gui`, `logic → gui` a `logic/model → Swing/AWT/JavaFX` (s rovnakými výnimkami ako v testoch JabRef: `javafx.collections`, `javafx.beans`, `Color`, `Pair`, `java.awt.geom`).
4. Porušenie v triede s anotáciou `@AllowedToUse…` sa počíta ako **schválená výnimka**, ostatné ako **neschválené porušenia**.
5. Drift index = porušenia na 1 000 importov medzi vrstvami gui/logic/model.

Analýza je čisto statická: zdrojové súbory sa čítajú cez `git cat-file`, z cudzieho repozitára sa nič nespúšťa ani nekompiluje. Celý beh (147 mesiacov) trvá približne 5 sekúnd.

## Výsledky

![Vývoj porušení v JabRef](outputs/jabref_porusenia.png)

| Obdobie | Pravidlo | Neschválené porušenia | Java súbory |
|---|---|---|---|
| 2015-08 (vznik balíkov logic/model) | nevynucované | 17 | 601 |
| 2015-11 – 2020-08 (≈ 5 rokov) | vynucované | 0 – 2 | 643 → 1 153 |
| 2020-09 – 2024-08 (4 roky) | **nevynucované** | 4 → **43** (logic → gui 4 → 25, model → gui 0 → 9) | 1 163 → 1 586 |
| 2024-09 (opätovné zapnutie) | vynucované | 15 | 1 618 |
| 2025-04 (moduly) – 2026-11 | vynucované | 9 → **1** | 1 690 → 2 300 |

Schválené výnimky `model → logic` neexistovali do augusta 2020; po zavedení anotácie `@AllowedToUseLogic` vzrástli z 12 na 59 importov.

**Interpretácia:**

1. **Kontrola zastaví drift takmer okamžite.** Po zavedení testu v októbri 2015 klesol počet porušení zo 17 na 0 za jeden mesiac a pri raste kódu o ≈ 80 % zostal päť rokov takmer nulový.
2. **Po vypnutí kontroly sa drift vracia.** Počas štyroch rokov s `@ArchIgnore` narástol počet neschválených porušení z 4 na 43 – plynulo, po malých krokoch, presne ako opisuje esej.
3. **Náprava je drahá.** Odstránenie nahromadeného driftu si v septembri 2024 vyžiadalo jeden veľký refactoring 572 súborov – zodpovedá to „obnovovaciemu“ mechanizmu podľa De Silvu a Balasubramaniama.
4. **Najsilnejšia ochrana je štrukturálna.** Po rozdelení na moduly je závislosť logic → gui nemožná už pri kompilácii a porušenia gui klesli na nulu.
5. **Výnimky sú tiež drift, len riadený.** Schválené výnimky model → logic stále rastú. ADR robí odklon viditeľným a vedomým, ale ho neodstraňuje.

## Limity

- Merajú sa iba `import` riadky; plne kvalifikované použitia tried bez importu nie sú zachytené (konzervatívny odhad). ArchUnit pracuje s bytecode, preto sa naše čísla môžu v jednotlivých mesiacoch líšiť od výsledku testov JabRef (napr. 2 – 4 porušenia logic → gui v období 2024-09 – 2025-03).
- Mesiace bez commitu na first-parent línii vetvy `main` (napr. 2016-09 – 2017-01) vo vzorke chýbajú.
- Ide o jeden projekt. Zmenu počtu porušení môžu ovplyvňovať aj iné udalosti (migrácia GUI zo Swingu na JavaFX, rast tímu), nejde preto o kontrolovaný experiment, ale o prípadovú štúdiu.

## Spustenie

```bash
# z koreňa repozitára, závislosti sú spoločné (requirements.txt)
python architectural_drift/jabref/jabref_drift_analysis.py   # pri prvom behu naklonuje JabRef (~300 MB) do external/
python architectural_drift/jabref/jabref_figures.py
python -m unittest discover -s architectural_drift/jabref/tests
```

Výstupy v `outputs/`:

- `jabref_monthly_violations.csv` – porušenia po mesiacoch a pravidlách,
- `jabref_enforcement_events.csv` – časová os vynucovania,
- `jabref_porusenia.png` – graf.
