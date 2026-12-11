# Architektonický drift

> Prehľad celého repozitára je v hlavnom [README.md](../README.md).

Experimenty k eseji **„Architektonický drift, ako zabrániť postupnému rozpadu softvérovej architektúry“**. Esej rozlišuje drift (odklon implementácie od plánovanej architektúry) a eróziu (narastajúci architektonický dlh) a porovnáva spôsoby, ako im predchádzať.

| Experiment | Čo robí | Dokumentácia |
|---|---|---|
| **Simulácia** | Porovnáva počas 25 sprintov tri prístupy k štvorvrstvovej architektúre: bez governance, periodické review a refactoring, priebežné guardrails v CI. | [simulation/README.md](simulation/README.md) |
| **Meranie na JabRef** | V histórii projektu JabRef (2014 – 2026) meria porušenia pravidiel vrstiev `gui → logic → model` pri zapnutej, vypnutej a opäť zapnutej automatickej kontrole. | [jabref/README.md](jabref/README.md) |

## Ako sa experimenty dopĺňajú

Simulácia ukazuje mechanizmus: bez kontroly drift a cena ďalších zmien rastú, príliš častý refactoring zase spotrebúva kapacitu. Priebežné pravidlá v CI zachytia väčšinu porušení ešte pred zlúčením kódu.

Meranie na JabRef to potvrdzuje na reálnom projekte. Kým bol test architektúry zapnutý, porušenia zostávali takmer nulové. Počas štyroch rokov s vypnutým testom narástli zo 4 na 43 a ich odstránenie si vyžiadalo refactoring 572 súborov. Najsilnejšou ochranou sa ukázalo štrukturálne oddelenie do modulov, pri ktorom porušenie neprejde už kompiláciou.

## Spustenie

Závislosti sú spoločné pre celý repozitár (pozri hlavný README). Postup spustenia, parametre a výstupy sú v README jednotlivých experimentov.
