# Tic-Tac-Square — Report di Computational Game Design

Sono state simulate e valutate sistematicamente **92 varianti** di Tris con pedina neutra `□`,
combinando **solver esatti** (Negamax Alpha-Beta & Expectiminimax con simmetria diedrale $D_4$),
**tornei multi-skill** (Random, Tattico 1-ply, Alpha-Beta, MCTS-UCT) e **Reinforcement Learning via self-play**
(rete neurale MLP value-function in NumPy con TD($\lambda$) e data augmentation $D_4$).

## 1. Verdetti del Solver Esatto (Griglia 3×3)

| Variante | Verdetto Esatto | Valore X | Pareggi Strong | Note |
|---|---|---:|---:|---|
| `proto_3x3_d6_wild` (Prototipo: 3×3 Dado (3/6) Jolly) | **STOCHASTIC_EXACT** | +0.380 | 4.2% | 3×3: dado d6, se esce 3 o 6 (1/3) obbligo di piazzare □ jolly (anche tris di □ vince). |
| `3x3_p1_over_opp_wild` (3×3 (1 □ ciascuno) Inquadra Avversario → Jolly) | **X_FORCED_WIN** | +1.000 | 0.0% | 3×3: 1 □ a testa; si disegna sopra una pedina avversaria trasformandola in jolly (no vittoria diretta con □). |
| `3x3_center_wild_p1_wall` (3×3 Centro □ Jolly + 1 □ Muro a testa) | **O_FORCED_WIN** | -1.000 | 0.0% | 3×3: la casella centrale parte già come □ jolly! Ogni giocatore ha 1 □ extra. |
| `3x3_p1_wild_empty` (3×3 (1 □ ciascuno) Jolly) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: 1 □ jolly a testa su cella vuota (serve almeno 1 propria pedina nella linea). |
| `proto_3x3_p3_over_wall` (Prototipo: 3×3 (3 □ ciascuno) Sovrascrivi Muro) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: 3 □ per giocatore, piazzabili anche sopra X/O come muro permanente. |
| `classic_3x3` (Tris Classico 3×3) | **FORCED_DRAW** | +0.000 | 100.0% | Tris classico 3×3 senza quadrati (riferimento: gioco risolto in pareggio). |
| `3x3_s2_over_opp_wall` (3×3 (2 □ condivisi) Sigilla Avversario) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: 2 □ condivisi; si possono disegnare solo sopra una pedina avversaria per bloccarla. |
| `proto_3x3_s3_over_wall` (Prototipo: 3×3 (3 □ condivisi) Sovrascrivi Muro) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: 3 □ condivisi tra i giocatori, piazzabili anche sopra X/O come muro. |
| `3x3_asym_0_1_over_wall` (3×3 (X:0, O:1 □) Sigillo Anti-X) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: solo O ha 1 □ per sigillare una cella o una X avversaria. |

## 2. Classifica Finale: Top 12 Varianti Scoperte

| # | ID | Variante | Score | Pareggi (Strong) | X / O (Strong) | Skill (AB vs Tact) | Uso □ | Mosse medie | Carta&Penna |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `r3_grav_5x5k4_p2_box_opp_wild` | Gravità 5×5 (k=4) · 2 □ ciascuno Inquadra → Jolly | **90.0** | 16.7% | 40% / 44% | 100.0% | 3.3 (100%) | 22.2 | 75% |
| 2 | `r3_grav_5x5k4_cad3_wild` | Gravità 5×5 (k=4) · Cadenza 3 Jolly | **87.2** | 0.0% | 48% / 52% | 86.1% | 5.2 (100%) | 16.3 | 75% |
| 3 | `r3_4x4k4_cad3_over_wild_single` | 4×4 (k=4) · Cadenza 3 Sovrascrivi Jolly Singolo | **82.7** | 12.5% | 69% / 19% | 86.1% | 4.2 (100%) | 12.9 | 81% |
| 4 | `r3_grav_5x5k4_p2_wild` | Gravità 5×5 (k=4) · 2 □ ciascuno Jolly | **82.5** | 50.0% | 23% / 27% | 81.9% | 1.7 (85%) | 22.9 | 80% |
| 5 | `r3_grav_5x5k4_p2_wall` | Gravità 5×5 (k=4) · 2 □ ciascuno Muro | **82.4** | 58.3% | 23% / 19% | 80.6% | 2.3 (96%) | 23.6 | 80% |
| 6 | `4x4k4_cadence3_wild` | 4×4 (k=4) · Cadenza (ogni 3ª mossa □ Jolly) | **81.3** | 12.5% | 21% / 67% | 91.7% | 4.4 (100%) | 14.2 | 87% |
| 7 | `r3_4x4k4_cad3_misere` | 4×4 (k=4) · Cadenza 3 Jolly Avvelenato (4 □ = perdi) | **80.9** | 12.5% | 27% / 60% | 86.1% | 4.5 (100%) | 14.2 | 81% |
| 8 | `r3_grav_5x5k4_s4_wild` | Gravità 5×5 (k=4) · 4 □ Condivisi Jolly | **80.5** | 60.4% | 12% / 27% | 93.1% | 1.7 (83%) | 23.0 | 80% |
| 9 | `r3_grav_5x5k4_cooldown_wild` | Gravità 5×5 (k=4) · □ Jolly Illimitati (no 2 di fila) | **80.0** | 58.3% | 17% / 25% | 88.9% | 1.9 (96%) | 23.3 | 77% |
| 10 | `proto_4x4k4_d6_wild` | Prototipo: 4×4 (k=4) Dado (3/6) Jolly | **78.7** | 6.2% | 50% / 44% | 50.0% | 3.4 (100%) | 10.3 | 77% |
| 11 | `r3_5x5k4_cad5_over_wild_single` | 5×5 (k=4) · Cadenza 5 Sovrascrivi Jolly | **77.8** | 0.0% | 22% / 78% | 88.9% | 2.3 (100%) | 12.8 | 72% |
| 12 | `proto_4x4k3_d6_wall` | Prototipo: 4×4 (k=3) Dado (3/6) Muro | **77.5** | 12.5% | 58% / 29% | 66.7% | 2.7 (88%) | 7.9 | 77% |

## 3. Confronto Quantitativo con Baseline e Prototipi Precedenti

| Categoria | ID | Variante | Score | Pareggi (Strong) | X / O | Skill (AB vs Tact) | Uso □ | Mosse |
|---|---|---|---:|---:|---:|---:|---:|---:|
| user_prototype | `proto_4x4k4_d6_wild` | Prototipo: 4×4 (k=4) Dado (3/6) Jolly | **78.7** | 6.2% | 50% / 44% | 50.0% | 3.4 (100%) | 10.3 |
| user_prototype | `proto_4x4k3_d6_wall` | Prototipo: 4×4 (k=3) Dado (3/6) Muro | **77.5** | 12.5% | 58% / 29% | 66.7% | 2.7 (88%) | 7.9 |
| baseline | `r3_grav_5x5k4_classic` | Gravità 5×5 (k=4) · Senza □ (riferimento) | **72.8** | 64.6% | 17% / 19% | 83.3% | 0.0 (0%) | 24.0 |
| user_prototype | `proto_4x4k3_coin_wild` | Prototipo: 4×4 (k=3) Moneta (50%) Jolly | **66.9** | 0.0% | 67% / 33% | 47.2% | 3.0 (100%) | 5.6 |
| user_prototype | `proto_3x3_d6_wild` | Prototipo: 3×3 Dado (3/6) Jolly | **62.9** | 4.2% | 67% / 29% | 40.3% | 2.1 (98%) | 5.4 |
| baseline | `classic_5x5_k4` | Tris 5×5 (linea da 4) | **49.3** | 93.8% | 6% / 0% | 58.3% | 0.0 (0%) | 24.0 |
| user_prototype | `proto_4x4k3_eraser` | Prototipo: 4×4 (k=3) Gomma (3 □ cancellano) | **46.9** | 0.0% | 100% / 0% | 50.0% | 2.2 (90%) | 9.2 |
| baseline | `classic_4x4_k3` | Tris 4×4 (linea da 3) | **43.1** | 0.0% | 100% / 0% | 50.0% | 0.0 (0%) | 7.2 |
| baseline | `classic_4x4_k4` | Tris 4×4 (linea da 4) | **28.9** | 100.0% | 0% / 0% | 50.0% | 0.0 (0%) | 16.0 |
| user_prototype | `proto_3x3_p3_over_wall` | Prototipo: 3×3 (3 □ ciascuno) Sovrascrivi Muro | **13.0** | 100.0% | 0% / 0% | 50.0% | 5.5 (100%) | 13.8 |
| baseline | `classic_3x3` | Tris Classico 3×3 | **12.9** | 100.0% | 0% / 0% | 56.9% | 0.0 (0%) | 9.0 |
| user_prototype | `proto_3x3_s3_over_wall` | Prototipo: 3×3 (3 □ condivisi) Sovrascrivi Muro | **9.6** | 100.0% | 0% / 0% | 50.0% | 3.0 (100%) | 11.0 |

## 4. Verifica Profonda con MCTS-UCT (Finaliste + Prototipi)

| Variante | MCTS X% | MCTS Pareggio% | MCTS O% | MCTS vs Tattico | Cambio Fronte | □ medi | Mosse |
|---|---:|---:|---:|---:|---:|---:|---:|
| `r3_grav_5x5k4_p2_box_opp_wild` (Gravità 5×5 (k=4) · 2 □ ciascuno Inquadra → Jolly) | 52.5% | 2.5% | 45.0% | 87.5% | 80.0% | 3.2 | 17.9 |
| `r3_grav_5x5k4_cad3_wild` (Gravità 5×5 (k=4) · Cadenza 3 Jolly) | 55.0% | 0.0% | 45.0% | 95.8% | 97.5% | 4.5 | 14.4 |
| `r3_4x4k4_cad3_over_wild_single` (4×4 (k=4) · Cadenza 3 Sovrascrivi Jolly Singolo) | 5.0% | 72.5% | 22.5% | 85.4% | 85.0% | 6.2 | 19.1 |
| `r3_grav_5x5k4_p2_wild` (Gravità 5×5 (k=4) · 2 □ ciascuno Jolly) | 45.0% | 15.0% | 40.0% | 66.7% | 92.5% | 3.8 | 22.0 |
| `r3_grav_5x5k4_p2_wall` (Gravità 5×5 (k=4) · 2 □ ciascuno Muro) | 35.0% | 45.0% | 20.0% | 60.4% | 82.5% | 4.0 | 23.9 |
| `4x4k4_cadence3_wild` (4×4 (k=4) · Cadenza (ogni 3ª mossa □ Jolly)) | 40.0% | 37.5% | 22.5% | 68.8% | 85.0% | 4.2 | 13.7 |
| `r3_4x4k4_cad3_misere` (4×4 (k=4) · Cadenza 3 Jolly Avvelenato (4 □ = perdi)) | 45.0% | 25.0% | 30.0% | 47.9% | 82.5% | 4.3 | 13.9 |
| `r3_grav_5x5k4_s4_wild` (Gravità 5×5 (k=4) · 4 □ Condivisi Jolly) | 42.5% | 35.0% | 22.5% | 75.0% | 82.5% | 3.3 | 23.6 |
| `r3_grav_5x5k4_cooldown_wild` (Gravità 5×5 (k=4) · □ Jolly Illimitati (no 2 di fila)) | 35.0% | 32.5% | 32.5% | 91.7% | 90.0% | 1.6 | 22.9 |
| `r3_5x5k4_cad5_over_wild_single` (5×5 (k=4) · Cadenza 5 Sovrascrivi Jolly) | 15.0% | 0.0% | 85.0% | 25.0% | 92.5% | 1.9 | 10.3 |
| `r3_4x4k4_cad3_over_wild_nowin` (4×4 (k=4) · Cadenza 3 Sovrascrivi Jolly (chiudi con X/O)) | 50.0% | 0.0% | 50.0% | 58.3% | 60.0% | 3.3 | 10.9 |
| `r3_grav_4x4k4_cad3_wild` (Gravità 4×4 (k=4) · Cadenza 3 Jolly) | 37.5% | 0.0% | 62.5% | 89.6% | 27.5% | 4.5 | 14.1 |
| `classic_3x3` (Tris Classico 3×3) | 52.5% | 47.5% | 0.0% | 52.1% | 45.0% | 0.0 | 8.0 |
| `r3_grav_5x5k4_classic` (Gravità 5×5 (k=4) · Senza □ (riferimento)) | 42.5% | 32.5% | 25.0% | 95.8% | 95.0% | 0.0 | 23.2 |
| `proto_4x4k4_d6_wild` (Prototipo: 4×4 (k=4) Dado (3/6) Jolly) | 45.0% | 17.5% | 37.5% | 20.8% | 45.0% | 3.3 | 9.8 |
| `proto_4x4k3_d6_wall` (Prototipo: 4×4 (k=3) Dado (3/6) Muro) | 65.0% | 15.0% | 20.0% | 47.9% | 40.0% | 3.0 | 8.2 |

## 5. Esperimenti di Reinforcement Learning (Self-Play Neural ValueNet)

| Variante | Episodi | RL vs Random | RL vs Tattico | Self-Play X / Draw / O | □ medi | Timing □ (Inizio/Metà/Fine) |
|---|---:|---:|---:|---|---:|---|
| `r3_grav_5x5k4_p2_box_opp_wild` | 400 | 100.0% | 53.3% | 98% / 0% / 2% | 2.7 | 37% / 37% / 26% |
| `r3_grav_5x5k4_cad3_wild` | 400 | 96.7% | 70.0% | 40% / 0% / 60% | 4.1 | 32% / 32% / 36% |
| `r3_4x4k4_cad3_over_wild_single` | 400 | 100.0% | 73.3% | 28% / 55% / 17% | 6.3 | 28% / 35% / 37% |
| `r3_grav_5x5k4_p2_wild` | 400 | 100.0% | 100.0% | 55% / 5% / 40% | 1.4 | 27% / 34% / 39% |
| `r3_grav_5x5k4_p2_wall` | 400 | 100.0% | 68.3% | 45% / 35% / 20% | 3.7 | 72% / 20% / 8% |
| `classic_3x3` | 400 | 98.3% | 56.7% | 38% / 62% / 0% | 0.0 | 0% / 0% / 0% |
| `proto_4x4k3_d6_wall` | 400 | 95.0% | 45.0% | 62% / 8% / 30% | 2.4 | 41% / 40% / 19% |

## 6. Grafici Generati
- `results/charts/ranking_overview.png`
- `results/charts/design_space_map.png`
- `results/charts/mcts_verification.png`
- `results/charts/rl_learning_curves.png`
