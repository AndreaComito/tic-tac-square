# Tic-Tac-Square

Esplorazione computazionale e web app per **Tic-Tac-Square**: una famiglia di varianti di Tris (Tic-Tac-Toe) che introducono una pedina neutra — il **quadrato (□)** — con l'obiettivo di superare il pareggio forzato del Tris classico mantenendo la semplicità del gioco con carta e penna.

## Obiettivi del progetto
1. **Esplorazione sistematica dello spazio di design**: griglie (`3×3`, `4×4`, `5×5`), lunghezze di vittoria (`k=3`, `k=4`), semantica del quadrato (jolly/wildcard, muro/blocco, sovrascrittura/sigillo, cancellazione, cattura neutra, ecc.), meccaniche di scelta (pool personale, pool condiviso, pool asimmetrico, deterministico vs aleatorio).
2. **Computational Intelligence & Ludometria**: solver esatti (Alpha-Beta con transposition table / Expectiminimax), tornei multi-skill (Random, Euristico, Minimax, MCTS-UCT), self-play Reinforcement Learning (TD / neural value-policy network) per misurare pareggi, bilanciamento X/O, skill gradient, drammaticità, uso effettivo del quadrato e semplicità carta-e-penna.
3. **Web App giocabile**: interfaccia leggera, intuitiva e fedele all'estetica carta-e-penna per giocare alle varianti migliori contro un amico o contro l'AI, con laboratorio regole integrato.

## Avvio rapido
```bash
# Installa dipendenze
uv sync

# Esegui i test
uv run pytest

# Avvia le simulazioni computazionali
uv run tts-explore

# Avvia la web app in locale
uv run tts-serve
```
