# Tic-Tac-Square

Esplorazione di **Computational Game Design** e **web app giocabile** per **Tic-Tac-Square**: una famiglia di varianti di Tris (Tic-Tac-Toe) che introducono una pedina neutra — il **quadrato (`□`)** — per superare il pareggio forzato del Tris classico mantenendo la semplicità del gioco con **carta e penna** (senza dadi e senza gomma).

## Principali Scoperte (67 Varianti Simulate)

Abbiamo esplorato sistematicamente **67 combinazioni** di griglia (`3×3`, `4×4`, `5×5`), lunghezza di vittoria (`k=3`, `k=4`), ruolo del quadrato (`jolly`, `jolly singolo`, `muro`, `jolly avvelenato`, `gomma`), posizionamento (`celle vuote`, `sovrascrittura`, `inquadra avversario`) e acquisizione (`cadenza fissa`, `pool personale`, `pool condiviso`, `pool asimmetrico`, `cooldown`, `dado/moneta`), usando:

- **Solver esatti** (Negamax Alpha-Beta & Expectiminimax con simmetria diedrale $D_4$)
- **Tornei multi-skill** (Random, Tattico 1-ply, Alpha-Beta, MCTS-UCT)
- **Reinforcement Learning via Self-Play** (rete neurale MLP value-function in NumPy con TD($\lambda$) e data augmentation $D_4$)

### Top 4 Varianti Scoperte (Zero Dadi, Zero Gomma)

| # | Variante | Regole Carta & Penna | Score | Pareggi (AB) | X / O (AB) | Skill (AB vs Tact) | MCTS X / D / O |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | **Inquadra & Conquista 5×5** (`r2_5x5k4_asym_1_2_box_opp_wild_nowin`) | 5×5 (k=4), X ha 1 `□`, O ha 2 `□`; disegna `□` sopra una pedina avversaria trasformandola in jolly (chiudi con X/O) | **81.7** | **0.0%** | 41% / 59% | 72.2% | **50% / 0% / 50%** |
| 2 | **Cadenza 3 · Jolly 4×4** (`4x4k4_cadence3_wild`) | 4×4 (k=4), zero pool e zero dadi: **ogni 3ª mossa** è obbligatoriamente un `□` jolly su cella vuota | **81.5** | **12.5%** | 21% / 67% | **91.7%** | 40% / 28% / 33% |
| 3 | **Sigillo Cadenza 4 · 4×4** (`r2_4x4k4_cadence4_over_wild_single`) | 4×4 (k=4), zero pool e zero dadi: **ogni 4ª mossa** si disegna un `□` jolly anche sopra X/O (max 1 `□`/linea) | **80.3** | **8.3%** | **52% / 40%** | 75.0% | 43% / 38% / 20% |
| 4 | **Inquadra 4×4 Asimmetrico** (`r2_4x4k4_asym_1_2_box_opp_wild_single`) | 4×4 (k=4), X ha 1 `□`, O ha 2 `□`; inquadra una pedina avversaria in jolly (max 1 `□`/linea) | **76.9** | **8.3%** | 12% / 79% | **93.1%** | 58% / 23% / 20% |

### Confronto con i Prototipi Iniziali e i Classici
- **3×3 (dimostrato dal solver esatto)**: *tutte* le varianti deterministiche 3×3 sono risolte in pareggio forzato (`0.000`) o vittoria forzata alla prima mossa (`±1.000`). Il dado d6 su 3×3 rompe il pareggio ma abbatte l'abilità (`AB vs Tact = 40.3%`).
- **Dado d6 su 4×4 (k=4)**: buon equilibrio (`50% / 44%`), ma bassa incidenza dell'abilità (`AB vs Tact = 50.0%`, `MCTS vs Tact = 41.7%`) — sostituire il dado 1/3 con la **Cadenza deterministica** (ogni 3ª o 4ª mossa) risolve completamente il problema!

Il report completo e i grafici sono disponibili in [results/REPORT.md](results/REPORT.md).

![Classifica Varianti](results/charts/ranking_overview.png)
![Mappa Spazio di Design](results/charts/design_space_map.png)

## Avvio Rapido

```bash
# Installa ambiente e dipendenze
uv sync

# Avvia la web app interattiva (http://127.0.0.1:8765)
uv run tts-serve

# Esegui i test unitari
uv run pytest

# Riesegui l'intera pipeline di simulazioni (solver, Alpha-Beta, MCTS, RL)
uv run tts-explore
```

## Struttura del Progetto

```text
tic-tac-square/
├── src/tic_tac_square/
│   ├── rules.py        # Catalogo dichiarativo di 67 varianti
│   ├── engine.py       # Motore di gioco completo
│   ├── solver.py       # Solver esatto Alpha-Beta & Expectiminimax (simmetria D4)
│   ├── agents.py       # Agenti Random, Tattico, Alpha-Beta, MCTS-UCT
│   ├── rl.py           # Self-Play Reinforcement Learning (MLP ValueNet in NumPy)
│   ├── metrics.py      # Ludometria e calcolo indice complessivo
│   ├── experiments.py  # Pipeline multi-stadio, grafici e report
│   └── server.py       # Server HTTP locale per la web app
├── web/                # Web app statica (HTML/CSS/ES modules) + AI client-side
├── results/            # Dati JSON, grafici PNG e report completo
└── tests/              # Suite pytest
```
