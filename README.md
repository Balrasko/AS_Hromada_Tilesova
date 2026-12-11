# Experimenty k esejam o softvérovej architektúre

Repozitár obsahuje reprodukovateľné experimenty v Pythone k dvom esejam. Ku každej eseji patrí simulácia, ktorá ilustruje mechanizmus a kompromisy, a empirické meranie v histórii reálnych open-source projektov. Simulácie sú zámerne jednoduché a didaktické: nie sú kalibrované na reálne dáta a nemajú slúžiť ako predikcia. Empirické merania sú prípadové štúdie, nie zovšeobecniteľné výsledky.

| Esej | Experiment | Otázka | Dokumentácia |
|---|---|---|---|
| [**Lean Architecture a technický dlh**](technical_debt/README.md) | Simulácia | Kedy je akceptovanie technického dlhu súčasťou lean prístupu a kedy je to len výhovorka? | [technical_debt/simulation](technical_debt/simulation/README.md) |
| | SATD (Prometheus, grpc-go) | Spláca sa dlh s vlastníkom alebo issue rýchlejšie a majú súbory s dlhom viac opráv? | [technical_debt/satd](technical_debt/satd/README.md) |
| [**Architektonický drift**](architectural_drift/README.md) | Simulácia | Ako zabrániť postupnému rozpadu softvérovej architektúry? | [architectural_drift/simulation](architectural_drift/simulation/README.md) |
| | Meranie na JabRef | Ako sa drift vyvíjal v reálnom projekte pri zapnutej a vypnutej kontrole pravidiel? | [architectural_drift/jabref](architectural_drift/jabref/README.md) |

## Štruktúra repozitára

```text
.
├── technical_debt/                        # esej: Lean Architecture a technický dlh
│   ├── README.md                          # prehľad experimentov k eseji
│   ├── simulation/                        # model lean / nekontrolovaný / clean dlh, neistota požiadaviek, grafy
│   └── satd/                              # SATD v histórii Prometheus a grpc-go
├── architectural_drift/                   # esej: Architektonický drift
│   ├── README.md                          # prehľad experimentov k eseji
│   ├── simulation/                        # model architektonického driftu, grafy
│   └── jabref/                            # meranie driftu v histórii JabRef
├── plot_style.py                          # spoločný štýl grafov (farby, veľkosti, 300 DPI, desatinná čiarka)
└── requirements.txt                       # spoločné závislosti
```

Každá esej má v priečinku prehľadové README a každý experiment vlastné README so spustením, parametrami, opisom metódy a interpretáciou výsledkov. Všetky výstupy aj naklonované repozitáre sa generujú a nie sú súčasťou repozitára.

## Inštalácia

Všetky experimenty majú spoločné závislosti:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Rýchle spustenie

```bash
# Lean Architecture a technický dlh: simulácia (výsledky do outputs/, grafy do figures/)
(cd technical_debt/simulation && python technical_debt_experiment.py && python figures.py)

# Lean Architecture a technický dlh: SATD (pri prvom behu naklonuje Prometheus a grpc-go)
python technical_debt/satd/satd_analysis.py
python technical_debt/satd/satd_figures.py

# Architektonický drift: simulácia (výsledky do outputs_architectural_drift/, grafy do figures_architectural_drift/)
(cd architectural_drift/simulation && python architectural_drift_experiment.py && python figures_architectural_drift.py)

# Architektonický drift: JabRef (pri prvom behu naklonuje JabRef)
python architectural_drift/jabref/jabref_drift_analysis.py
python architectural_drift/jabref/jabref_figures.py
```

## Testy

```bash
for d in technical_debt/simulation technical_debt/satd architectural_drift/simulation architectural_drift/jabref; do
  python -m unittest discover -s "$d/tests"
done
```

Testy overujú reprodukovateľnosť (pevný seed), úplnosť výsledkov, zamýšľané kompromisy modelov a správnosť klasifikácie a sledovania v empirických meraniach.

## Autori a licencia

Filip Hromada, Johanna Tilešová.
