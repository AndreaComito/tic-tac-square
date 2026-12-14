# Tic-Tac-Square — Report di Computational Game Design

Sono state simulate e valutate sistematicamente **67 varianti** di Tris con pedina neutra `□`,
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
| `3x3_asym_0_1_over_wall` (3×3 (X:0, O:1 □) Sigillo Anti-X) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: solo O ha 1 □ per sigillare una cella o una X avversaria. |
| `classic_3x3` (Tris Classico 3×3) | **FORCED_DRAW** | +0.000 | 100.0% | Tris classico 3×3 senza quadrati (riferimento: gioco risolto in pareggio). |
| `3x3_s2_over_opp_wall` (3×3 (2 □ condivisi) Sigilla Avversario) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: 2 □ condivisi; si possono disegnare solo sopra una pedina avversaria per bloccarla. |
| `proto_3x3_s3_over_wall` (Prototipo: 3×3 (3 □ condivisi) Sovrascrivi Muro) | **FORCED_DRAW** | +0.000 | 100.0% | 3×3: 3 □ condivisi tra i giocatori, piazzabili anche sopra X/O come muro. |

## 2. Classifica Finale: Top 12 Varianti Scoperte

| # | ID | Variante | Score | Pareggi (Strong) | X / O (Strong) | Skill (AB vs Tact) | Uso □ | Mosse medie | Carta&Penna |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `r2_5x5k4_asym_1_2_box_opp_wild_nowin` | 5×5 (k=4) · Asimmetrico (X:1, O:2 □) Inquadra → Jolly | **81.7** | 0.0% | 41% / 59% | 72.2% | 1.3 (94%) | 13.3 | 76% |
| 2 | `4x4k4_cadence3_wild` | 4×4 (k=4) · Cadenza (ogni 3ª mossa □ Jolly) | **81.5** | 12.5% | 21% / 67% | 91.7% | 4.4 (100%) | 14.2 | 87% |
| 3 | `r2_4x4k4_cadence4_over_wild_single` | 4×4 (k=4) · Cadenza (ogni 4ª mossa □ Jolly Sovrascrivi) | **80.3** | 8.3% | 52% / 40% | 75.0% | 3.1 (100%) | 13.2 | 81% |
| 4 | `proto_4x4k4_d6_wild` | Prototipo: 4×4 (k=4) Dado (3/6) Jolly | **79.4** | 6.2% | 50% / 44% | 50.0% | 3.4 (100%) | 10.3 | 77% |
| 5 | `proto_4x4k3_d6_wall` | Prototipo: 4×4 (k=3) Dado (3/6) Muro | **77.7** | 12.5% | 58% / 29% | 66.7% | 2.7 (88%) | 7.9 | 77% |
| 6 | `r2_4x4k4_asym_1_2_box_opp_wild_single` | 4×4 (k=4) · Asimmetrico (X:1, O:2 □) Inquadra Jolly Singolo | **76.9** | 8.3% | 12% / 79% | 93.1% | 2.3 (92%) | 15.2 | 84% |
| 7 | `r2_5x5k4_s3_box_opp_wild_nowin` | 5×5 (k=4) · 3 □ Condivisi Inquadra Avversario → Jolly | **74.8** | 0.0% | 59% / 41% | 52.8% | 1.3 (97%) | 14.2 | 78% |
| 8 | `proto_4x4k3_coin_wild` | Prototipo: 4×4 (k=3) Moneta (50%) Jolly | **70.4** | 0.0% | 67% / 33% | 47.2% | 3.0 (100%) | 5.6 | 77% |
| 9 | `4x4k3_s3_over_wall` | 4×4 (k=3) · 3 □ Condivisi Sovrascrivi Muro | **69.7** | 93.8% | 2% / 4% | 70.8% | 3.0 (100%) | 18.5 | 92% |
| 10 | `5x5k4_p2_box_opp_wild_nowin` | 5×5 (k=4) · 2 □ ciascuno Inquadra Avversario → Jolly | **69.0** | 0.0% | 78% / 22% | 52.8% | 1.4 (100%) | 13.2 | 78% |
| 11 | `r2_4x4k4_p1_over_wild` | 4×4 (k=4) · 1 □ ciascuno Sovrascrivi Jolly | **68.2** | 0.0% | 100% / 0% | 61.1% | 1.6 (94%) | 9.7 | 92% |
| 12 | `proto_3x3_d6_wild` | Prototipo: 3×3 Dado (3/6) Jolly | **65.0** | 4.2% | 67% / 29% | 40.3% | 2.1 (98%) | 5.4 | 82% |

## 3. Confronto Quantitativo con Baseline e Prototipi Precedenti

| Categoria | ID | Variante | Score | Pareggi (Strong) | X / O | Skill (AB vs Tact) | Uso □ | Mosse |
|---|---|---|---:|---:|---:|---:|---:|---:|
| user_prototype | `proto_4x4k4_d6_wild` | Prototipo: 4×4 (k=4) Dado (3/6) Jolly | **79.4** | 6.2% | 50% / 44% | 50.0% | 3.4 (100%) | 10.3 |
| user_prototype | `proto_4x4k3_d6_wall` | Prototipo: 4×4 (k=3) Dado (3/6) Muro | **77.7** | 12.5% | 58% / 29% | 66.7% | 2.7 (88%) | 7.9 |
| user_prototype | `proto_4x4k3_coin_wild` | Prototipo: 4×4 (k=3) Moneta (50%) Jolly | **70.4** | 0.0% | 67% / 33% | 47.2% | 3.0 (100%) | 5.6 |
| user_prototype | `proto_3x3_d6_wild` | Prototipo: 3×3 Dado (3/6) Jolly | **65.0** | 4.2% | 67% / 29% | 40.3% | 2.1 (98%) | 5.4 |
| user_prototype | `proto_4x4k3_eraser` | Prototipo: 4×4 (k=3) Gomma (3 □ cancellano) | **53.0** | 0.0% | 100% / 0% | 50.0% | 2.2 (90%) | 9.2 |
| baseline | `classic_4x4_k3` | Tris 4×4 (linea da 3) | **48.6** | 0.0% | 100% / 0% | 50.0% | 0.0 (0%) | 7.2 |
| baseline | `classic_5x5_k4` | Tris 5×5 (linea da 4) | **47.4** | 93.8% | 6% / 0% | 58.3% | 0.0 (0%) | 24.0 |
| baseline | `classic_4x4_k4` | Tris 4×4 (linea da 4) | **30.9** | 100.0% | 0% / 0% | 50.0% | 0.0 (0%) | 16.0 |
| user_prototype | `proto_3x3_p3_over_wall` | Prototipo: 3×3 (3 □ ciascuno) Sovrascrivi Muro | **16.0** | 100.0% | 0% / 0% | 50.0% | 5.5 (100%) | 13.8 |
| baseline | `classic_3x3` | Tris Classico 3×3 | **13.8** | 100.0% | 0% / 0% | 56.9% | 0.0 (0%) | 9.0 |
| user_prototype | `proto_3x3_s3_over_wall` | Prototipo: 3×3 (3 □ condivisi) Sovrascrivi Muro | **12.2** | 100.0% | 0% / 0% | 50.0% | 3.0 (100%) | 11.0 |

## 4. Verifica Profonda con MCTS-UCT (Finaliste + Prototipi)

| Variante | MCTS X% | MCTS Pareggio% | MCTS O% | MCTS vs Tattico | Cambio Fronte | □ medi | Mosse |
|---|---:|---:|---:|---:|---:|---:|---:|
| `r2_5x5k4_asym_1_2_box_opp_wild_nowin` (5×5 (k=4) · Asimmetrico (X:1, O:2 □) Inquadra → Jolly) | 50.0% | 0.0% | 50.0% | 25.0% | 65.0% | 0.9 | 10.9 |
| `4x4k4_cadence3_wild` (4×4 (k=4) · Cadenza (ogni 3ª mossa □ Jolly)) | 40.0% | 27.5% | 32.5% | 58.3% | 82.5% | 4.0 | 13.0 |
| `r2_4x4k4_cadence4_over_wild_single` (4×4 (k=4) · Cadenza (ogni 4ª mossa □ Jolly Sovrascrivi)) | 42.5% | 37.5% | 20.0% | 66.7% | 77.5% | 3.7 | 15.6 |
| `r2_4x4k4_asym_1_2_box_opp_wild_single` (4×4 (k=4) · Asimmetrico (X:1, O:2 □) Inquadra Jolly Singolo) | 57.5% | 22.5% | 20.0% | 37.5% | 45.0% | 1.4 | 11.9 |
| `r2_5x5k4_s3_box_opp_wild_nowin` (5×5 (k=4) · 3 □ Condivisi Inquadra Avversario → Jolly) | 55.0% | 0.0% | 45.0% | 33.3% | 65.0% | 1.1 | 10.4 |
| `4x4k3_s3_over_wall` (4×4 (k=3) · 3 □ Condivisi Sovrascrivi Muro) | 20.0% | 62.5% | 17.5% | 47.9% | 70.0% | 3.0 | 17.0 |
| `5x5k4_p2_box_opp_wild_nowin` (5×5 (k=4) · 2 □ ciascuno Inquadra Avversario → Jolly) | 70.0% | 0.0% | 30.0% | 16.7% | 57.5% | 1.0 | 10.8 |
| `r2_4x4k4_p1_over_wild` (4×4 (k=4) · 1 □ ciascuno Sovrascrivi Jolly) | 57.5% | 12.5% | 30.0% | 22.9% | 20.0% | 1.2 | 8.3 |
| `r2_4x4k4_s4_box_opp_wild_single` (4×4 (k=4) · 4 □ Condivisi Inquadra Jolly Singolo) | 27.5% | 57.5% | 15.0% | 58.3% | 80.0% | 3.0 | 16.1 |
| `r2_4x4k4_s3_wild_single_over` (4×4 (k=4) · 3 □ Condivisi Jolly Singolo (max 1 □/linea)) | 60.0% | 27.5% | 12.5% | 37.5% | 32.5% | 1.4 | 10.8 |
| `classic_3x3` (Tris Classico 3×3) | 65.0% | 35.0% | 0.0% | 56.2% | 32.5% | 0.0 | 7.7 |
| `proto_3x3_d6_wild` (Prototipo: 3×3 Dado (3/6) Jolly) | 60.0% | 0.0% | 40.0% | 56.2% | 12.5% | 1.5 | 4.8 |
| `proto_4x4k4_d6_wild` (Prototipo: 4×4 (k=4) Dado (3/6) Jolly) | 52.5% | 12.5% | 35.0% | 41.7% | 22.5% | 2.8 | 8.7 |
| `proto_4x4k3_d6_wall` (Prototipo: 4×4 (k=3) Dado (3/6) Muro) | 32.5% | 22.5% | 45.0% | 47.9% | 42.5% | 3.5 | 9.5 |
| `proto_4x4k3_eraser` (Prototipo: 4×4 (k=3) Gomma (3 □ cancellano)) | 95.0% | 0.0% | 5.0% | 50.0% | 37.5% | 0.1 | 6.0 |

## 5. Esperimenti di Reinforcement Learning (Self-Play Neural ValueNet)

| Variante | Episodi | RL vs Random | RL vs Tattico | Self-Play X / Draw / O | □ medi | Timing □ (Inizio/Metà/Fine) |
|---|---:|---:|---:|---|---:|---|
| `r2_5x5k4_asym_1_2_box_opp_wild_nowin` | 400 | 100.0% | 40.0% | 75% / 0% / 25% | 0.9 | 36% / 55% / 9% |
| `4x4k4_cadence3_wild` | 400 | 100.0% | 31.7% | 65% / 12% / 23% | 3.2 | 35% / 28% / 37% |
| `r2_4x4k4_cadence4_over_wild_single` | 400 | 98.3% | 55.0% | 62% / 23% / 15% | 3.7 | 24% / 40% / 36% |
| `r2_4x4k4_asym_1_2_box_opp_wild_single` | 400 | 100.0% | 55.0% | 30% / 50% / 20% | 2.6 | 56% / 26% / 18% |
| `r2_5x5k4_s3_box_opp_wild_nowin` | 400 | 100.0% | 50.0% | 53% / 0% / 47% | 0.7 | 12% / 51% / 37% |
| `classic_3x3` | 400 | 98.3% | 56.7% | 38% / 62% / 0% | 0.0 | 0% / 0% / 0% |
| `proto_4x4k3_d6_wall` | 400 | 95.0% | 45.0% | 62% / 8% / 30% | 2.4 | 41% / 40% / 19% |

## 6. Grafici Generati
- `results/charts/ranking_overview.png`
- `results/charts/design_space_map.png`
- `results/charts/mcts_verification.png`
- `results/charts/rl_learning_curves.png`
