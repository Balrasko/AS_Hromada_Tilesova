# SATD experiment – riadený a neriadený technický dlh v reálnych projektoch

> Experiment k eseji [Lean Architecture a technický dlh](../README.md). Prehľad celého repozitára je v hlavnom [README.md](../../README.md).

Empirické doplnenie k eseji **„Lean Architecture a technický dlh ako vedomá voľba“**. Simulácia ([`../simulation/technical_debt_experiment.py`](../simulation/README.md)) ukazuje, že rozhodujúci je mechanizmus splácania dlhu. Esej tvrdí, že prijateľný dlh je **riadený**: zámerný, evidovaný, s vlastníkom a plánom splatenia. Tento experiment to overuje na reálnych dátach.

## Čo meriame

**Self-admitted technical debt (SATD)** je dlh, ktorý vývojár sám priznal komentárom `TODO`, `FIXME`, `HACK` alebo `XXX`. Komentáre delíme na dve skupiny:

| Skupina | Príklad | Význam |
|---|---|---|
| **riadený** | `// TODO(beorn7): …`, `// TODO(#1234): …`, `// TODO: see #8313` | dlh má vlastníka alebo je evidovaný v issue trackeri |
| **neriadený** | `// TODO: fix later` | holá poznámka bez vlastníka a evidencie |

Hypotézy:

1. **Životnosť:** riadený dlh sa spláca rýchlejšie ako neriadený.
2. **Úrok:** súbory s dlhom majú viac opravných commitov ako súbory bez dlhu.

## Prečo Prometheus a grpc-go

Go projekty používajú konvenciu `TODO(vlastník)`, takže obe skupiny sú dostatočne veľké. V JabRefe (z experimentu k Essay 2) neodkazuje na issue ani jeden zo 155 komentárov a etcd má iba približne 12 % riadených komentárov.

- [Prometheus](https://github.com/prometheus/prometheus): 8 899 commitov na hlavnej línii od roku 2012.
- [grpc-go](https://github.com/grpc/grpc-go): 4 634 commitov od roku 2015, iný tím a iná kultúra; slúži na overenie, či výsledok nie je náhodou jedného projektu.

## Metóda

1. Prechádza sa celá hlavná línia (`git log --first-parent`, merge commity porovnané s prvým rodičom) s rozdielmi po riadkoch. Merajú sa produkčné Go súbory bez `_test.go`, `vendor/`, `testdata/` a generovaných `*.pb.go`.
2. Každý pridaný SATD komentár je nová inštancia dlhu. Ak sa rovnaký text v tom istom commite odstráni a pridá inde, ide o presun. Ak sa v tom istom súbore zmení iba text komentára, ide o úpravu toho istého dlhu (skupina sa určuje pri vzniku). Inak sa odstránenie počíta ako splatenie, pričom zmazanie celého súboru sa eviduje zvlášť.
3. **Životnosť:** Kaplan-Meierove krivky prežitia; dlh, ktorý v kóde stále je, sa počíta ako cenzurovaný. Skupiny sa porovnávajú log-rank testom.
4. **Úrok:** na začiatku každého mesiaca sa každý súbor zaradí do skupiny *neriadený* (má aspoň jeden neriadený dlh), *riadený* alebo *bez SATD*. Počítajú sa commity, ktoré súbor počas mesiaca zmenili a ich správa obsahuje `fix` alebo `bug`. Počet sa delí veľkosťou súboru (KLOC-mesiace).
5. **Kontrola správnosti:** počet otvorených inštancií na konci histórie sa zhoduje s `git grep` v aktuálnom stave (Prometheus 178, grpc-go 135). Sledovaný počet súborov a riadkov sa zhoduje presne (462 súborov / 171 839 riadkov a 633 súborov / 123 798 riadkov).

Analýza je čisto statická: číta sa iba výstup `git log`, z cudzích repozitárov sa nič nespúšťa. Celý beh trvá rádovo desiatky sekúnd.

## Výsledky

### 1. Životnosť dlhu

![Prežitie SATD od roku 2017](outputs/satd_prezitie_od_2017.png)

| | Prometheus riadený | Prometheus neriadený | grpc-go riadený | grpc-go neriadený |
|---|---|---|---|---|
| **od 2017:** pridané | 274 | 101 | 215 | 308 |
| medián životnosti (dni) | **665** | **1 324** | 271 | 304 |
| po roku ešte trvá | 57 % | 70 % | 47 % | 46 % |
| log-rank p | **0,019** | | 0,91 | |
| **celá história:** pridané | 372 | 225 | 262 | 357 |
| medián životnosti (dni) | 322 | 199 | 395 | 373 |
| log-rank p | 0,0009 | | 0,98 | |
| **celá história, bez zmazaných súborov:** medián (dni) | 665 | 644 | 499 | 416 |
| log-rank p | 0,085 | | 0,97 | |

### 2. „Úrok“: opravné commity

![Opravné commity podľa skupiny súborov](outputs/satd_opravy.png)

| Pomer opravných commitov na KLOC a mesiac (95 % IS) | Prometheus | grpc-go |
|---|---|---|
| riadený dlh vs bez SATD | 1,22 [1,11; 1,33] | 2,56 [2,21; 2,96] |
| neriadený dlh vs bez SATD | 1,18 [1,07; 1,30] | 1,74 [1,54; 1,95] |
| neriadený vs riadený | 0,97 [0,87; 1,08] | 0,68 [0,58; 0,79] |

## Interpretácia

1. **Hypotéza o životnosti sa potvrdila iba čiastočne.** V Promethee sa od roku 2017 riadený dlh spláca približne dvakrát rýchlejšie (medián 665 vs 1 324 dní, p = 0,019). V grpc-go medzi skupinami rozdiel nie je.
2. **Za celú históriu Promethea vychádza výsledok opačne**: neriadený dlh mizne rýchlejšie. Takmer celý rozdiel však spôsobuje mazanie súborov v ranej fáze projektu (2013 – 2015), keď vzniklo najviac neriadených komentárov a kód sa často prepisoval. Po vylúčení zmazaných súborov rozdiel nie je významný (p = 0,085).
3. **Súbory s dlhom majú vyšší „úrok“.** V oboch projektoch majú súbory so SATD o 18 až 156 % viac opravných commitov na KLOC ako súbory bez neho. Ide však o koreláciu: zložité a často menené súbory priťahujú dlh aj chyby.
4. **Riadený dlh nemá nižší úrok.** V grpc-go majú súbory s riadeným dlhom dokonca viac opráv. Pravdepodobne preto, že vlastníka dostávajú dôležité a aktívne časti kódu.

Pre esej z toho vyplýva: samotné označenie vlastníka nestačí. Riadenosť pomáha, keď je súčasťou procesu (Prometheus v zrelej fáze), ale `TODO(meno)` bez skutočného plánu splatenia sa správa podobne ako holé `TODO`. To zodpovedá tvrdeniu eseje, že rozhodujúci je mechanizmus splácania, nie iba vedomie o dlhu.

## Limity

- **Hranica 2017 bola zvolená až po prvom behu** (po zistení vplyvu ranej fázy Promethea). Je to test robustnosti, nie vopred stanovená hypotéza, a tak to treba v eseji aj uviesť.
- Odstránenie komentára nemusí znamenať splatenie dlhu a nie každý dlh je priznaný komentárom (Zampetti a kol., 2018).
- `TODO(x)` nie je vždy vlastník; niekedy je to téma, napr. `TODO(retry)`.
- Opravné commity sa určujú podľa slov v správe commitu, čo je iba hrubý odhad chybovosti. Pri merge commitoch sa počíta celá správa vrátane názvu vetvy.
- Ide o dva projekty v jednom jazyku; výsledky nie sú zovšeobecniteľné, ide o prípadovú štúdiu.

## Spustenie

```bash
# z koreňa repozitára, závislosti sú spoločné (requirements.txt)
python technical_debt/satd/satd_analysis.py    # pri prvom behu naklonuje Prometheus (~310 MB) a grpc-go (~50 MB) do external/
python technical_debt/satd/satd_figures.py
python -m unittest discover -s technical_debt/satd/tests
```

Výstupy v `outputs/`:

- `satd_summary.csv` – súhrnná tabuľka,
- `<projekt>_satd_instances.csv` – každý SATD komentár: text, skupina, súbor, kedy vznikol a zanikol,
- `<projekt>_survival.csv` – Kaplan-Meierove krivky,
- `<projekt>_file_months.csv` – súbor-mesiace, zmeny a opravné commity podľa skupiny,
- `satd_prezitie_od_2017.png`, `satd_prezitie_cela_historia.png`, `satd_opravy.png` – grafy.
