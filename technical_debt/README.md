# Lean Architecture a technický dlh

> Prehľad celého repozitára je v hlavnom [README.md](../README.md).

Experimenty k eseji **„Lean Architecture a technický dlh ako vedomá voľba“**. Esej tvrdí, že akceptovať technický dlh môže byť súčasťou lean prístupu, ale iba ak je dlh **riadený**: zámerný, evidovaný, s vlastníkom a plánom splatenia. Inak ide o výhovorku.

| Experiment | Čo robí | Dokumentácia |
|---|---|---|
| **Simulácia** | Porovnáva počas 24 sprintov stratégie lean / riadený dlh, nekontrolovaný dlh a clean od začiatku, vrátane neistoty požiadaviek a citlivosti hranice splácania. | [simulation/README.md](simulation/README.md) |
| **SATD (Prometheus, grpc-go)** | V histórii dvoch reálnych projektov meria, či sa dlh priznaný komentárom `TODO`/`FIXME` s vlastníkom alebo issue spláca rýchlejšie a či majú súbory s dlhom viac opráv. | [satd/README.md](satd/README.md) |

## Ako sa experimenty dopĺňajú

Simulácia ukazuje mechanizmus: rozhodujúce nie je, či tím dlh prijme, ale či ho systematicky spláca. Riadený dlh drží cenu zmien v kontrolovanom pásme, nekontrolovaný ju nelineárne zvyšuje. Clean prístup nie je automaticky najlepší pri krátkom horizonte alebo vysokej neistote.

Meranie SATD tento mechanizmus overuje na reálnych dátach. V Promethee sa od roku 2017 riadený dlh spláca približne dvakrát rýchlejšie, v grpc-go rozdiel nie je. Súbory s dlhom majú v oboch projektoch viac opravných commitov, riadený dlh však nemá nižší „úrok“. Samotné označenie vlastníka teda nestačí; pomáha až vtedy, keď je súčasťou procesu splácania.

## Spustenie

Závislosti sú spoločné pre celý repozitár (pozri hlavný README). Postup spustenia, parametre a výstupy sú v README jednotlivých experimentov.
