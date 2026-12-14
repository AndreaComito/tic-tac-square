# Tic-Tac-Square

🎮 **Gioca online (GitHub Pages):** https://andreacomito.github.io/tic-tac-square/

Esplorazione di **Computational Game Design** e **web app giocabile** per **Tic-Tac-Square**: una famiglia di varianti di Tris (Tic-Tac-Toe) che introducono una pedina neutra — il **quadrato (`□`)** — con l'obiettivo di:
1. **Superare il pareggio forzato** del Tris classico;
2. Garantire **simmetria totale tra X e O** (nessun vantaggio pratico per il primo o secondo giocatore, e pari divertimento/accesso ai quadrati per entrambi);
3. Mantenere la semplicità **carta e penna** (zero dadi, zero gomma).

## Principali Scoperte (92 Varianti Simulate)

Abbiamo esplorato sistematicamente **92 combinazioni** usando:
- **Solver esatti** (Negamax Alpha-Beta & Expectiminimax con simmetria diedrale D₄);
- **Tornei multi-skill** (Random, Tattico 1-ply, Alpha-Beta, MCTS-UCT);
- **Self-Play Reinforcement Learning** (rete neurale MLP value-function in NumPy con TD(λ) e data augmentation).

### Top 5 Varianti Simmetriche Scoperte (X e O alla pari, Zero Dadi, Zero Gomma)

| # | Variante | Regole Carta & Penna | Score | Pareggi (AB) | X / O (AB) | Skill AB | MCTS X / D / O | MCTS Skill |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | **Gravità 5×5 · Inquadra 2 `□`** (`r3_grav_5x5k4_p2_box_opp_wild`) | 5×5 dal basso verso l'alto (quaderno a quadretti), linea da 4; **2 `□` a testa** per inquadrare una pedina avversaria trasformandola in jolly condiviso (chiudi con X/O) | **90.0** | **16.7%** | **40% / 44%** | **100.0%** | **53% / 3% / 45%** | **87.5%** |
| 2 | **Gravità 5×5 · Cadenza 3 Jolly** (`r3_grav_5x5k4_cad3_wild`) | 5×5 con gravità, linea da 4, **zero pool e zero dadi**: **ogni 3ª mossa** (X e O alternati!) cade un `□` jolly | **87.2** | **0.0%** | **48% / 52%** | **86.1%** | **55% / 0% / 45%** | **95.8%** |
| 3 | **Gravità 5×5 · 2 `□` Jolly** (`r3_grav_5x5k4_p2_wild`) | 5×5 con gravità, linea da 4; **2 `□` jolly a testa** da far cadere in colonna quando si vuole | **82.5** | 50.0% | **23% / 27%** | 81.9% | **45% / 15% / 40%** | 66.7% (RL **100%**) |
| 4 | **4×4 Libero · Cadenza 3 Jolly** (`4x4k4_cadence3_wild`) | 4×4 senza gravità, linea da 4, **zero pool e zero dadi**: **ogni 3ª mossa** (X e O alternati) piazzi un `□` jolly | **81.3** | **12.5%** | 21% / 67% | **91.7%** | **40% / 38% / 23%** | 68.8% |
| 5 | **5×5 Libero · 3 `□` Condivisi** (`r2_5x5k4_s3_box_opp_wild_nowin`) | 5×5 senza gravità, linea da 4; **3 `□` condivisi** per inquadrare una pedina avversaria in jolly (chiudi con X/O) | **71.0** | **0.0%** | **59% / 41%** | 52.8% | **55% / 0% / 45%** | 33.3% (RL **53/47%**) |

### Prova di controllo: il valore reale dei quadrati `□`
- **Gravità 5×5 *senza* `□`** (`r3_grav_5x5k4_classic`): **64.6% di pareggi** in Alpha-Beta (32.5% in MCTS).
- **Con i quadrati neutri `□`**: i pareggi scendono a **0–16.7%**, l'equilibrio X/O è attorno al **50/50** su Alpha-Beta, MCTS e RL, e l'abilità resta all'**86–100%**.
- **3×3 (solver esatto)** e **Dado d6**: su 3×3 tutte le varianti deterministiche sono risolte; il dado d6 su 4×4 riduce i pareggi ma abbatte l'abilità (`MCTS vs Tattico = 20.8%` contro `95.8%` di Gravità Cadenza 3).

Report completo e grafici in [results/REPORT.md](results/REPORT.md).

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
