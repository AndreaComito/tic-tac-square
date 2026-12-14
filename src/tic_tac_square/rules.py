"""Declarative rule specification and curated design-space catalog for Tic-Tac-Square."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

SquareRole = Literal[
    "none",
    "wall",
    "wildcard",
    "wildcard_pure_win",
    "wildcard_single",
    "misere_square",
    "line_clear",
]

SquarePlacement = Literal[
    "empty_only",
    "overwrite_any",
    "overwrite_opponent",
    "overwrite_piece_only",
    "overwrite_opponent_only",
]

SquareMode = Literal[
    "none",
    "personal_pool",
    "shared_pool",
    "die_forced",
    "cooldown",
    "cadence",
]


@dataclass(frozen=True)
class GameRules:
    """Complete, serializable rule specification for a Tic-Tac-Square variant."""

    id: str
    name: str
    category: str
    description: str
    board_size: int = 3
    win_length: int = 3
    square_role: SquareRole = "none"
    square_placement: SquarePlacement = "empty_only"
    square_mode: SquareMode = "none"
    squares_x: int = 0
    squares_o: int = 0
    shared_squares: int = 0
    forced_prob: float = 0.0
    cadence_n: int = 3
    no_win_on_square_turn: bool = False
    no_square_first_move: bool = False
    center_starts_square: bool = False
    max_plies: int = 64

    @property
    def is_stochastic(self) -> bool:
        return self.square_mode == "die_forced" and 0.0 < self.forced_prob < 1.0

    @property
    def needs_eraser(self) -> bool:
        return self.square_role == "line_clear"

    @property
    def needs_die_or_coin(self) -> bool:
        return self.is_stochastic

    def pen_and_paper_score(self) -> float:
        """Estimate pen-and-paper simplicity on a [0, 1] scale.

        Penalizes extra physical tools (die/coin, eraser), huge boards,
        complex conditional restrictions, and high cognitive bookkeeping.
        """
        score = 1.0
        if self.needs_die_or_coin:
            score -= 0.18
        if self.needs_eraser:
            score -= 0.22
        if self.board_size == 4:
            score -= 0.05
        elif self.board_size >= 5:
            score -= 0.14
        if self.square_role in ("wildcard_single", "misere_square"):
            score -= 0.06
        if self.square_mode in ("personal_pool", "shared_pool"):
            # Easy to track with 1-3 tally marks on paper
            total = self.shared_squares if self.square_mode == "shared_pool" else max(self.squares_x, self.squares_o)
            if total > 4:
                score -= 0.08
            else:
                score -= 0.03
        elif self.square_mode == "cadence":
            score -= 0.08
        if self.no_win_on_square_turn:
            score -= 0.05
        if self.no_square_first_move:
            score -= 0.03
        if self.squares_x != self.squares_o and self.square_mode == "personal_pool":
            score -= 0.02
        return round(max(0.0, min(1.0, score)), 3)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["is_stochastic"] = self.is_stochastic
        d["needs_eraser"] = self.needs_eraser
        d["needs_die_or_coin"] = self.needs_die_or_coin
        d["pen_and_paper_score"] = self.pen_and_paper_score()
        return d


def build_variant_catalog() -> list[GameRules]:
    """Build a comprehensive, systematic catalog of ~48 Tic-Tac-Square variants.

    Includes:
    - Classic baselines (3x3 k=3, 4x4 k=3, 4x4 k=4, 5x5 k=4)
    - The user's prior playtest prototypes (d6 3/6 forced square, 6x6/4x4, eraser line-clear)
    - Broad exploration across grid x win-k x square_role x placement x acquisition/balance
    """
    variants: list[GameRules] = [
        # =====================================================================
        # 1. BASELINES (Classic Tic-Tac-Toe without squares)
        # =====================================================================
        GameRules(
            id="classic_3x3",
            name="Tris Classico 3×3",
            category="baseline",
            description="Tris classico 3×3 senza quadrati (riferimento: gioco risolto in pareggio).",
            board_size=3,
            win_length=3,
        ),
        GameRules(
            id="classic_4x4_k3",
            name="Tris 4×4 (linea da 3)",
            category="baseline",
            description="Griglia 4×4, vince chi allinea 3 simboli, senza quadrati.",
            board_size=4,
            win_length=3,
        ),
        GameRules(
            id="classic_4x4_k4",
            name="Tris 4×4 (linea da 4)",
            category="baseline",
            description="Griglia 4×4, vince chi allinea 4 simboli, senza quadrati.",
            board_size=4,
            win_length=4,
        ),
        GameRules(
            id="classic_5x5_k4",
            name="Tris 5×5 (linea da 4)",
            category="baseline",
            description="Griglia 5×5, vince chi allinea 4 simboli, senza quadrati.",
            board_size=5,
            win_length=4,
        ),
        # =====================================================================
        # 2. USER PROTOTYPES (Prior ideas to benchmark quantitatively)
        # =====================================================================
        GameRules(
            id="proto_3x3_d6_wild",
            name="Prototipo: 3×3 Dado (3/6) Jolly",
            category="user_prototype",
            description="3×3: dado d6, se esce 3 o 6 (1/3) obbligo di piazzare □ jolly (anche tris di □ vince).",
            board_size=3,
            win_length=3,
            square_role="wildcard_pure_win",
            square_placement="empty_only",
            square_mode="die_forced",
            forced_prob=1.0 / 3.0,
        ),
        GameRules(
            id="proto_4x4k3_d6_wall",
            name="Prototipo: 4×4 (k=3) Dado (3/6) Muro",
            category="user_prototype",
            description="4×4 k=3: dado d6 (3 o 6) obbliga a piazzare □ muro su cella vuota.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="empty_only",
            square_mode="die_forced",
            forced_prob=1.0 / 3.0,
        ),
        GameRules(
            id="proto_4x4k4_d6_wild",
            name="Prototipo: 4×4 (k=4) Dado (3/6) Jolly",
            category="user_prototype",
            description="4×4 k=4: dado d6 (3 o 6) obbliga a piazzare □ jolly (anche 4 □ vince).",
            board_size=4,
            win_length=4,
            square_role="wildcard_pure_win",
            square_placement="empty_only",
            square_mode="die_forced",
            forced_prob=1.0 / 3.0,
        ),
        GameRules(
            id="proto_4x4k3_coin_wild",
            name="Prototipo: 4×4 (k=3) Moneta (50%) Jolly",
            category="user_prototype",
            description="4×4 k=3: lancio moneta (50%) obbliga a piazzare □ jolly su cella vuota.",
            board_size=4,
            win_length=3,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="die_forced",
            forced_prob=0.5,
        ),
        GameRules(
            id="proto_4x4k3_eraser",
            name="Prototipo: 4×4 (k=3) Gomma (3 □ cancellano)",
            category="user_prototype",
            description="4×4 k=3: pool condiviso di 4 □; allineare 3 □ li cancella dalla griglia (gomma).",
            board_size=4,
            win_length=3,
            square_role="line_clear",
            square_placement="empty_only",
            square_mode="shared_pool",
            shared_squares=4,
        ),
        GameRules(
            id="proto_3x3_p3_over_wall",
            name="Prototipo: 3×3 (3 □ ciascuno) Sovrascrivi Muro",
            category="user_prototype",
            description="3×3: 3 □ per giocatore, piazzabili anche sopra X/O come muro permanente.",
            board_size=3,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=3,
            squares_o=3,
        ),
        GameRules(
            id="proto_3x3_s3_over_wall",
            name="Prototipo: 3×3 (3 □ condivisi) Sovrascrivi Muro",
            category="user_prototype",
            description="3×3: 3 □ condivisi tra i giocatori, piazzabili anche sopra X/O come muro.",
            board_size=3,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=3,
        ),
        # =====================================================================
        # 3. 3×3 EXPLORATION (Can neutral squares fix 3×3?)
        # =====================================================================
        GameRules(
            id="3x3_p1_wild_empty",
            name="3×3 (1 □ ciascuno) Jolly",
            category="3x3_explore",
            description="3×3: 1 □ jolly a testa su cella vuota (serve almeno 1 propria pedina nella linea).",
            board_size=3,
            win_length=3,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
        ),
        GameRules(
            id="3x3_p1_over_opp_wild",
            name="3×3 (1 □ ciascuno) Inquadra Avversario → Jolly",
            category="3x3_explore",
            description="3×3: 1 □ a testa; si disegna sopra una pedina avversaria trasformandola in jolly (no vittoria diretta con □).",
            board_size=3,
            win_length=3,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="3x3_asym_0_1_over_wall",
            name="3×3 (X:0, O:1 □) Sigillo Anti-X",
            category="3x3_explore",
            description="3×3: solo O ha 1 □ per sigillare una cella o una X avversaria.",
            board_size=3,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=0,
            squares_o=1,
        ),
        GameRules(
            id="3x3_center_wild_p1_wall",
            name="3×3 Centro □ Jolly + 1 □ Muro a testa",
            category="3x3_explore",
            description="3×3: la casella centrale parte già come □ jolly! Ogni giocatore ha 1 □ extra.",
            board_size=3,
            win_length=3,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
            center_starts_square=True,
        ),
        GameRules(
            id="3x3_s2_over_opp_wall",
            name="3×3 (2 □ condivisi) Sigilla Avversario",
            category="3x3_explore",
            description="3×3: 2 □ condivisi; si possono disegnare solo sopra una pedina avversaria per bloccarla.",
            board_size=3,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=2,
        ),
        # =====================================================================
        # 4. 4×4 (k=3) EXPLORATION — Taming X's advantage with Walls & Seals!
        # =====================================================================
        GameRules(
            id="4x4k3_p2_wall_empty",
            name="4×4 (k=3) · 2 □ ciascuno Muro",
            category="4x4_k3",
            description="4×4 linea da 3: 2 □ muro a testa su celle vuote.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="empty_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="4x4k3_p2_over_wall",
            name="4×4 (k=3) · 2 □ ciascuno Sovrascrivi Muro",
            category="4x4_k3",
            description="4×4 linea da 3: 2 □ a testa, piazzabili su vuote o sopra X/O per sigillarli come muri.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="4x4k3_p3_over_wall",
            name="4×4 (k=3) · 3 □ ciascuno Sovrascrivi Muro",
            category="4x4_k3",
            description="4×4 linea da 3: 3 □ a testa, piazzabili su vuote o sopra X/O come muri.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=3,
            squares_o=3,
        ),
        GameRules(
            id="4x4k3_p2_box_opp_wall",
            name="4×4 (k=3) · 2 □ ciascuno Inquadra Avversario (Muro)",
            category="4x4_k3",
            description="4×4 linea da 3: 2 □ a testa; si disegnano solo attorno a una pedina avversaria per neutralizzarla in muro.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="4x4k3_p3_box_opp_wall",
            name="4×4 (k=3) · 3 □ ciascuno Inquadra Avversario (Muro)",
            category="4x4_k3",
            description="4×4 linea da 3: 3 □ a testa; si disegnano solo sopra una pedina avversaria trasformandola in muro.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=3,
            squares_o=3,
        ),
        GameRules(
            id="4x4k3_asym_1_2_over_wall",
            name="4×4 (k=3) · Asimmetrico (X:1, O:2 □) Sigillo Muro",
            category="4x4_k3_asymmetric",
            description="4×4 linea da 3: X ha 1 □, O ha 2 □ (compensa il primo turno); sovrascrivono qualsiasi cella come muro.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=2,
        ),
        GameRules(
            id="4x4k3_asym_2_3_box_opp_wall",
            name="4×4 (k=3) · Asimmetrico (X:2, O:3 □) Inquadra Avversario",
            category="4x4_k3_asymmetric",
            description="4×4 linea da 3: X ha 2 □, O ha 3 □; si disegnano solo sopra pedine avversarie sigillandole in muri.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=3,
        ),
        GameRules(
            id="4x4k3_s3_over_wall",
            name="4×4 (k=3) · 3 □ Condivisi Sovrascrivi Muro",
            category="4x4_k3",
            description="4×4 linea da 3: pool condiviso di 3 □ per sigillare celle vuote o pedine.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=3,
        ),
        GameRules(
            id="4x4k3_s4_box_opp_wall",
            name="4×4 (k=3) · 4 □ Condivisi Inquadra Avversario",
            category="4x4_k3",
            description="4×4 linea da 3: 4 □ condivisi; si disegnano sopra una pedina avversaria trasformandola in muro.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=4,
        ),
        GameRules(
            id="4x4k3_cooldown_over_wall",
            name="4×4 (k=3) · □ Illimitati (no 2 di fila) Sigillo Muro",
            category="4x4_k3_creative",
            description="4×4 linea da 3: niente conteggio pool! Puoi sigillare una cella/pedina avversaria con □, ma mai due turni di fila.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="cooldown",
        ),
        GameRules(
            id="4x4k3_p2_box_opp_wild_nowin",
            name="4×4 (k=3) · 2 □ ciascuno Cattura Neutra (Jolly)",
            category="4x4_k3_creative",
            description="4×4 linea da 3: 2 □ a testa; inquadra una pedina avversaria rendendola □ jolly condiviso (non può vincere nello stesso turno).",
            board_size=4,
            win_length=3,
            square_role="wildcard_single",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="4x4k3_cadence3_wall",
            name="4×4 (k=3) · Cadenza (ogni 3ª mossa □ Muro)",
            category="4x4_k3_creative",
            description="4×4 linea da 3: zero dadi e zero pool! Ogni 3ª mossa della partita deve essere un □ muro (anche su pedina avversaria).",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="cadence",
            cadence_n=3,
        ),
        # =====================================================================
        # 5. 4×4 (k=4) EXPLORATION — Breaking 4×4 draws with Wildcards & Conversions!
        # =====================================================================
        GameRules(
            id="4x4k4_p2_wild_empty",
            name="4×4 (k=4) · 2 □ ciascuno Jolly",
            category="4x4_k4",
            description="4×4 linea da 4: 2 □ jolly a testa su celle vuote (serve almeno 1 propria pedina).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="4x4k4_p3_wild_empty",
            name="4×4 (k=4) · 3 □ ciascuno Jolly",
            category="4x4_k4",
            description="4×4 linea da 4: 3 □ jolly a testa su celle vuote (serve almeno 1 propria pedina).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="personal_pool",
            squares_x=3,
            squares_o=3,
        ),
        GameRules(
            id="4x4k4_p2_wild_pure",
            name="4×4 (k=4) · 2 □ ciascuno Jolly (+ 4 □ vince)",
            category="4x4_k4",
            description="4×4 linea da 4: 2 □ jolly a testa su celle vuote; anche 4 □ in fila fa vincere chi li completa.",
            board_size=4,
            win_length=4,
            square_role="wildcard_pure_win",
            square_placement="empty_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="4x4k4_s3_wild_empty",
            name="4×4 (k=4) · 3 □ Condivisi Jolly",
            category="4x4_k4",
            description="4×4 linea da 4: pool condiviso di 3 □ jolly su celle vuote.",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="shared_pool",
            shared_squares=3,
        ),
        GameRules(
            id="4x4k4_s4_wild_pure",
            name="4×4 (k=4) · 4 □ Condivisi Jolly (+ 4 □ vince)",
            category="4x4_k4",
            description="4×4 linea da 4: 4 □ condivisi su celle vuote; valgono come jolly e 4 □ allineati danno vittoria!",
            board_size=4,
            win_length=4,
            square_role="wildcard_pure_win",
            square_placement="empty_only",
            square_mode="shared_pool",
            shared_squares=4,
        ),
        GameRules(
            id="4x4k4_p2_over_wild",
            name="4×4 (k=4) · 2 □ ciascuno Sovrascrivi Jolly",
            category="4x4_k4_overwrite",
            description="4×4 linea da 4: 2 □ a testa; disegnabili su vuote o sopra X/O trasformandoli in □ jolly!",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="4x4k4_p2_over_wild_nowin",
            name="4×4 (k=4) · 2 □ ciascuno Sovrascrivi Jolly (no win diretto)",
            category="4x4_k4_overwrite",
            description="4×4 linea da 4: 2 □ a testa, sovrascrivono anche X/O in □ jolly, ma non possono essere la mossa vincente diretta.",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="4x4k4_p3_box_opp_wild",
            name="4×4 (k=4) · 3 □ ciascuno Inquadra Avversario → Jolly",
            category="4x4_k4_overwrite",
            description="4×4 linea da 4: 3 □ a testa; si disegnano solo sopra pedine avversarie per convertirle in □ jolly condivisi!",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=3,
            squares_o=3,
        ),
        GameRules(
            id="4x4k4_p2_box_opp_wild_nowin",
            name="4×4 (k=4) · 2 □ ciascuno Inquadra Avversario → Jolly (no win diretto)",
            category="4x4_k4_overwrite",
            description="4×4 linea da 4: 2 □ a testa; inquadra una pedina avversaria rendendola □ jolly condiviso (devi chiudere con X/O).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="4x4k4_s3_over_wild_nowin",
            name="4×4 (k=4) · 3 □ Condivisi Sovrascrivi Jolly (no win diretto)",
            category="4x4_k4_overwrite",
            description="4×4 linea da 4: 3 □ condivisi; sovrascrivono vuote o pedine in □ jolly (non vince nel turno del □).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=3,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="4x4k4_s4_box_opp_wild_nowin",
            name="4×4 (k=4) · 4 □ Condivisi Inquadra Avversario → Jolly",
            category="4x4_k4_overwrite",
            description="4×4 linea da 4: 4 □ condivisi; si disegnano sopra pedine avversarie convertendole in jolly (devi chiudere con X/O).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=4,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="4x4k4_cooldown_wild",
            name="4×4 (k=4) · □ Illimitati (no 2 di fila) Jolly",
            category="4x4_k4_creative",
            description="4×4 linea da 4: □ jolly illimitati su celle vuote, ma mai due □ di fila! (Zero contatori su carta.)",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="cooldown",
        ),
        GameRules(
            id="4x4k4_cooldown_misere",
            name="4×4 (k=4) · □ Illimitati Jolly Avvelenato (4 □ = perdi!)",
            category="4x4_k4_creative",
            description="4×4 linea da 4: □ è un jolly (no 2 di fila), MA completare 4 □ in fila ti fa PERDERE subito!",
            board_size=4,
            win_length=4,
            square_role="misere_square",
            square_placement="empty_only",
            square_mode="cooldown",
        ),
        GameRules(
            id="4x4k4_cooldown_over_wild_nowin",
            name="4×4 (k=4) · □ Illimitati (no 2 di fila) Inquadra → Jolly",
            category="4x4_k4_creative",
            description="4×4 linea da 4: zero pool! Inquadra una pedina avversaria in □ jolly (no 2 □ di fila, devi chiudere con X/O).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="cooldown",
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="4x4k4_cadence3_wild",
            name="4×4 (k=4) · Cadenza (ogni 3ª mossa □ Jolly)",
            category="4x4_k4_creative",
            description="4×4 linea da 4: zero dadi e zero pool! Ogni 3ª mossa è obbligatoriamente un □ jolly su cella vuota.",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="cadence",
            cadence_n=3,
        ),
        GameRules(
            id="4x4k4_asym_1_2_over_wild",
            name="4×4 (k=4) · Asimmetrico (X:1, O:2 □) Sovrascrivi Jolly",
            category="4x4_k4_asymmetric",
            description="4×4 linea da 4: X ha 1 □, O ha 2 □; sovrascrivono vuote o pedine in □ jolly (no vittoria diretta con □).",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=2,
            no_win_on_square_turn=True,
        ),
        # =====================================================================
        # 6. 5×5 (k=4) EXPLORATION — Spacious tactical canvas
        # =====================================================================
        GameRules(
            id="5x5k4_p2_over_wall",
            name="5×5 (k=4) · 2 □ ciascuno Sovrascrivi Muro",
            category="5x5_k4",
            description="5×5 linea da 4: 2 □ a testa per sigillare celle vuote o pedine avversarie.",
            board_size=5,
            win_length=4,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
        ),
        GameRules(
            id="5x5k4_p2_box_opp_wild_nowin",
            name="5×5 (k=4) · 2 □ ciascuno Inquadra Avversario → Jolly",
            category="5x5_k4",
            description="5×5 linea da 4: 2 □ a testa; inquadra una pedina avversaria in □ jolly (non vince nel turno del □).",
            board_size=5,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=2,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="5x5k4_s4_wild_empty",
            name="5×5 (k=4) · 4 □ Condivisi Jolly",
            category="5x5_k4",
            description="5×5 linea da 4: 4 □ jolly condivisi su celle vuote.",
            board_size=5,
            win_length=4,
            square_role="wildcard",
            square_placement="empty_only",
            square_mode="shared_pool",
            shared_squares=4,
        ),
        GameRules(
            id="5x5k4_center_cooldown_over_wall",
            name="5×5 (k=4) · Centro □ + Sigillo a Cooldown",
            category="5x5_k4_creative",
            description="5×5 linea da 4: centro parte come □ muro; □ illimitati su pedine avversarie (no 2 di fila).",
            board_size=5,
            win_length=4,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="cooldown",
            center_starts_square=True,
        ),
        GameRules(
            id="5x5k4_asym_2_3_box_opp_wall",
            name="5×5 (k=4) · Asimmetrico (X:2, O:3 □) Inquadra Muro",
            category="5x5_k4",
            description="5×5 linea da 4: X ha 2 □, O ha 3 □; si disegnano sopra pedine avversarie sigillandole in muri.",
            board_size=5,
            win_length=4,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=2,
            squares_o=3,
        ),
        # =====================================================================
        # 7. ROUND-2 EVOLVED VARIANTS (Targeted Pareto-frontier refinements)
        # =====================================================================
        GameRules(
            id="r2_4x4k3_p1_over_wall",
            name="4×4 (k=3) · 1 □ ciascuno Sovrascrivi Muro",
            category="r2_evolved",
            description="4×4 linea da 3: 1 □ a testa; sovrascrive qualsiasi cella/pedina in muro permanente.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
        ),
        GameRules(
            id="r2_4x4k3_p1_box_opp_wall",
            name="4×4 (k=3) · 1 □ ciascuno Inquadra Avversario (Muro)",
            category="r2_evolved",
            description="4×4 linea da 3: 1 □ a testa; si disegna solo sopra una pedina avversaria sigillandola in muro.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
        ),
        GameRules(
            id="r2_4x4k3_s2_over_wall",
            name="4×4 (k=3) · 2 □ Condivisi Sovrascrivi Muro",
            category="r2_evolved",
            description="4×4 linea da 3: pool condiviso di 2 □; sigillano qualsiasi cella o pedina in muro.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=2,
        ),
        GameRules(
            id="r2_4x4k3_s2_box_opp_wall",
            name="4×4 (k=3) · 2 □ Condivisi Inquadra Avversario",
            category="r2_evolved",
            description="4×4 linea da 3: 2 □ condivisi; si disegnano solo sopra pedine avversarie per sigillarle.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=2,
        ),
        GameRules(
            id="r2_4x4k3_asym_1_2_box_opp_wall",
            name="4×4 (k=3) · Asimmetrico (X:1, O:2 □) Inquadra Avversario",
            category="r2_evolved",
            description="4×4 linea da 3: X ha 1 □, O ha 2 □; si disegnano solo sopra pedine avversarie sigillandole in muri.",
            board_size=4,
            win_length=3,
            square_role="wall",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=2,
        ),
        GameRules(
            id="r2_4x4k3_s3_over_misere",
            name="4×4 (k=3) · 3 □ Condivisi Jolly Avvelenato",
            category="r2_evolved",
            description="4×4 linea da 3: 3 □ condivisi su pedine avversarie; sono jolly ma 3 □ in fila fanno perdere!",
            board_size=4,
            win_length=3,
            square_role="misere_square",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=3,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="r2_4x4k4_p1_over_wild",
            name="4×4 (k=4) · 1 □ ciascuno Sovrascrivi Jolly",
            category="r2_evolved",
            description="4×4 linea da 4: 1 □ d'oro a testa; trasforma qualsiasi cella o pedina in □ jolly.",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
        ),
        GameRules(
            id="r2_4x4k4_p1_box_opp_wild",
            name="4×4 (k=4) · 1 □ ciascuno Inquadra Avversario → Jolly",
            category="r2_evolved",
            description="4×4 linea da 4: 1 □ a testa; inquadra una pedina avversaria trasformandola in □ jolly condiviso.",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
        ),
        GameRules(
            id="r2_4x4k4_s2_over_wild",
            name="4×4 (k=4) · 2 □ Condivisi Sovrascrivi Jolly",
            category="r2_evolved",
            description="4×4 linea da 4: solo 2 □ condivisi tra entrambi; trasformano una cella o pedina in □ jolly.",
            board_size=4,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=2,
        ),
        GameRules(
            id="r2_4x4k4_s3_wild_single_over",
            name="4×4 (k=4) · 3 □ Condivisi Jolly Singolo (max 1 □/linea)",
            category="r2_evolved",
            description="4×4 linea da 4: 3 □ condivisi sovrascrivibili; al massimo 1 □ vale per ciascuna linea vincente.",
            board_size=4,
            win_length=4,
            square_role="wildcard_single",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=3,
        ),
        GameRules(
            id="r2_4x4k4_asym_1_2_box_opp_wild_single",
            name="4×4 (k=4) · Asimmetrico (X:1, O:2 □) Inquadra Jolly Singolo",
            category="r2_evolved",
            description="4×4 linea da 4: X ha 1 □, O ha 2 □; inquadrano pedine avversarie in jolly (max 1 □ per linea).",
            board_size=4,
            win_length=4,
            square_role="wildcard_single",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=2,
        ),
        GameRules(
            id="r2_4x4k4_s4_box_opp_wild_single",
            name="4×4 (k=4) · 4 □ Condivisi Inquadra Jolly Singolo",
            category="r2_evolved",
            description="4×4 linea da 4: 4 □ condivisi; si disegnano su pedine avversarie (max 1 □ per linea vincente).",
            board_size=4,
            win_length=4,
            square_role="wildcard_single",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=4,
        ),
        GameRules(
            id="r2_4x4k4_s4_over_misere",
            name="4×4 (k=4) · 4 □ Condivisi Inquadra Jolly Avvelenato",
            category="r2_evolved",
            description="4×4 linea da 4: 4 □ condivisi su pedine avversarie; sono jolly ma 4 □ in fila fanno perdere!",
            board_size=4,
            win_length=4,
            square_role="misere_square",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=4,
        ),
        GameRules(
            id="r2_4x4k4_cadence4_over_wild_single",
            name="4×4 (k=4) · Cadenza (ogni 4ª mossa □ Jolly Sovrascrivi)",
            category="r2_evolved",
            description="4×4 linea da 4: zero pool e zero dadi! Ogni 4ª mossa è un □ jolly sovrascrivibile (max 1 □/linea).",
            board_size=4,
            win_length=4,
            square_role="wildcard_single",
            square_placement="overwrite_any",
            square_mode="cadence",
            cadence_n=4,
        ),
        GameRules(
            id="r2_5x5k4_asym_1_2_box_opp_wild_nowin",
            name="5×5 (k=4) · Asimmetrico (X:1, O:2 □) Inquadra → Jolly",
            category="r2_evolved",
            description="5×5 linea da 4: X ha 1 □, O ha 2 □; inquadrano pedine avversarie in □ jolly (chiudi con X/O).",
            board_size=5,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=2,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="r2_5x5k4_s3_box_opp_wild_nowin",
            name="5×5 (k=4) · 3 □ Condivisi Inquadra Avversario → Jolly",
            category="r2_evolved",
            description="5×5 linea da 4: 3 □ condivisi; inquadrano pedine avversarie in □ jolly (devi chiudere con X/O).",
            board_size=5,
            win_length=4,
            square_role="wildcard",
            square_placement="overwrite_opponent_only",
            square_mode="shared_pool",
            shared_squares=3,
            no_win_on_square_turn=True,
        ),
        GameRules(
            id="r2_5x5k4_s2_over_wall",
            name="5×5 (k=4) · 2 □ Condivisi Sovrascrivi Muro",
            category="r2_evolved",
            description="5×5 linea da 4: 2 □ condivisi per sigillare qualsiasi cella o pedina in muro.",
            board_size=5,
            win_length=4,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="shared_pool",
            shared_squares=2,
        ),
        GameRules(
            id="r2_5x5k4_p1_over_wall",
            name="5×5 (k=4) · 1 □ ciascuno Sovrascrivi Muro",
            category="r2_evolved",
            description="5×5 linea da 4: 1 □ a testa per sigillare una cella o una pedina avversaria in muro.",
            board_size=5,
            win_length=4,
            square_role="wall",
            square_placement="overwrite_any",
            square_mode="personal_pool",
            squares_x=1,
            squares_o=1,
        ),
    ]
    return variants


def get_variant_map() -> dict[str, GameRules]:
    return {v.id: v for v in build_variant_catalog()}
