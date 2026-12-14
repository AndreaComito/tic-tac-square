"""Ludometrics and game quality evaluation for Tic-Tac-Square variants."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random

from tic_tac_square.agents import (
    AlphaBetaAgent,
    MCTSAgent,
    RandomAgent,
    TacticalAgent,
    evaluate_state,
)
from tic_tac_square.engine import PLAYER_O, PLAYER_X, apply_move, new_game
from tic_tac_square.rules import GameRules


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


@dataclass
class MatchStats:
    games: int
    x_win_rate: float
    o_win_rate: float
    draw_rate: float
    avg_plies: float
    std_plies: float
    avg_squares: float
    avg_overwrites: float
    avg_clears: float
    pct_games_with_square: float
    lead_change_rate: float
    avg_volatility: float
    avg_contested_frac: float


def simulate_series(
    rules: GameRules,
    agent_x,
    agent_o,
    n_games: int,
    seed: int = 100,
    track_drama: bool = False,
) -> MatchStats:
    """Play `n_games` with `agent_x` as X and `agent_o` as O, collecting ludometrics."""
    rng = random.Random(seed)
    x_wins = 0
    o_wins = 0
    draws = 0
    plies_list: list[int] = []
    sq_total = 0
    ow_total = 0
    cl_total = 0
    games_with_sq = 0
    lead_changes_games = 0
    vol_sum = 0.0
    contested_sum = 0.0

    for _ in range(n_games):
        st = new_game(rules, rng)
        evals: list[float] = []
        if track_drama:
            evals.append(evaluate_state(st, PLAYER_X))
        while not st.is_terminal:
            actor = agent_x if st.current_player == PLAYER_X else agent_o
            mv = actor.select_move(st, rng)
            st = apply_move(st, mv, rng=rng, inplace=True)
            if track_drama:
                evals.append(evaluate_state(st, PLAYER_X))

        if st.winner == PLAYER_X:
            x_wins += 1
        elif st.winner == PLAYER_O:
            o_wins += 1
        else:
            draws += 1

        plies_list.append(st.plies)
        sq_total += st.squares_played
        ow_total += st.overwrites_played
        cl_total += st.clears_triggered
        if st.squares_played > 0:
            games_with_sq += 1

        if track_drama and len(evals) >= 2:
            diffs = [abs(evals[i] - evals[i - 1]) for i in range(1, len(evals))]
            vol_sum += sum(diffs) / len(diffs)
            # Count sign changes beyond a tiny deadband (+/-0.08)
            signs = [1 if e > 0.08 else (-1 if e < -0.08 else 0) for e in evals[:-1]]
            nonzero = [s for s in signs if s != 0]
            changed = any(nonzero[i] != nonzero[i - 1] for i in range(1, len(nonzero)))
            if changed:
                lead_changes_games += 1
            contested = sum(1 for e in evals[:-1] if abs(e) < 0.65)
            contested_sum += contested / max(1, len(evals) - 1)

    mean_p = sum(plies_list) / max(1, n_games)
    var_p = sum((p - mean_p) ** 2 for p in plies_list) / max(1, n_games)
    return MatchStats(
        games=n_games,
        x_win_rate=round(x_wins / n_games, 4),
        o_win_rate=round(o_wins / n_games, 4),
        draw_rate=round(draws / n_games, 4),
        avg_plies=round(mean_p, 2),
        std_plies=round(math.sqrt(var_p), 2),
        avg_squares=round(sq_total / n_games, 2),
        avg_overwrites=round(ow_total / n_games, 2),
        avg_clears=round(cl_total / n_games, 2),
        pct_games_with_square=round(games_with_sq / n_games, 4),
        lead_change_rate=round(lead_changes_games / n_games, 4) if track_drama else 0.0,
        avg_volatility=round(vol_sum / n_games, 4) if track_drama else 0.0,
        avg_contested_frac=round(contested_sum / n_games, 4) if track_drama else 0.0,
    )


def simulate_skill_match(
    rules: GameRules,
    strong_agent,
    weak_agent,
    n_games: int,
    seed: int = 200,
) -> float:
    """Balanced X/O score of `strong_agent` vs `weak_agent` (1=win, 0.5=draw, 0=loss)."""
    rng = random.Random(seed)
    score = 0.0
    for g in range(n_games):
        strong_is_x = (g % 2 == 0)
        st = new_game(rules, rng)
        while not st.is_terminal:
            actor = strong_agent if ((st.current_player == PLAYER_X) == strong_is_x) else weak_agent
            mv = actor.select_move(st, rng)
            st = apply_move(st, mv, rng=rng, inplace=True)
        if st.winner == 0:
            score += 0.5
        elif (st.winner == PLAYER_X and strong_is_x) or (st.winner == PLAYER_O and not strong_is_x):
            score += 1.0
    return round(score / max(1, n_games), 4)


@dataclass
class VariantReport:
    variant_id: str
    name: str
    category: str
    board_size: int
    win_length: int
    square_role: str
    square_placement: str
    square_mode: str
    is_symmetric_agency: bool
    gravity: bool
    first_move_is_square: bool
    pen_and_paper_score: float
    exact_verdict: str
    exact_value_x: float | None
    strong_stats: dict
    tactical_stats: dict
    strong_vs_tactical: float
    tactical_vs_random: float
    # Component scores [0, 1]
    decisiveness_score: float
    balance_score: float
    skill_score: float
    drama_score: float
    square_engagement_score: float
    pacing_score: float
    overall_score: float

    def to_dict(self) -> dict:
        return asdict(self)


def compute_scores(
    rules: GameRules,
    strong: MatchStats,
    tactical: MatchStats,
    strong_vs_tactical: float,
    tactical_vs_random: float,
    exact_verdict: str,
) -> dict[str, float]:
    """Compute transparent sub-scores and composite Game Design Index in [0, 100]."""
    # 1. Decisiveness (breaks the draw problem!)
    weighted_draw = 0.65 * strong.draw_rate + 0.35 * tactical.draw_rate
    decisiveness = _clamp(1.0 - weighted_draw)

    # 2. First/Second player balance (penalizes both X-stomp and 100%-draw illusion)
    dec_strong = strong.x_win_rate + strong.o_win_rate
    dec_tact = tactical.x_win_rate + tactical.o_win_rate
    bias_strong = abs(strong.x_win_rate - strong.o_win_rate) / max(dec_strong, 0.25)
    bias_tact = abs(tactical.x_win_rate - tactical.o_win_rate) / max(dec_tact, 0.25)
    raw_balance = _clamp(1.0 - 0.7 * bias_strong - 0.3 * bias_tact)
    # Gate balance if the game barely produces decisive outcomes
    balance = raw_balance * _clamp(decisiveness / 0.35)

    # 3. Skill expressiveness (skill must dominate luck & triviality)
    s_tact = _clamp((strong_vs_tactical - 0.50) / 0.42)
    s_rand = _clamp((tactical_vs_random - 0.50) / 0.45)
    skill = 0.72 * s_tact + 0.28 * s_rand

    # 4. Drama / Strategic Tension (lead swings, volatility, midgame uncertainty)
    vol_norm = _clamp(strong.avg_volatility / 0.28)
    lc_norm = _clamp(strong.lead_change_rate / 0.55)
    cont_norm = _clamp((strong.avg_contested_frac - 0.25) / 0.55)
    drama = 0.40 * lc_norm + 0.30 * vol_norm + 0.30 * cont_norm

    # 5. Square engagement (are neutral squares genuinely integral?)
    if rules.square_role == "none":
        sq_eng = 0.0
    else:
        used_rate = 0.6 * strong.pct_games_with_square + 0.4 * tactical.pct_games_with_square
        avg_sq = 0.6 * strong.avg_squares + 0.4 * tactical.avg_squares
        # Sweet spot: 1.5 - 5.5 squares/game
        if avg_sq <= 0.0:
            qty_score = 0.0
        elif avg_sq < 1.5:
            qty_score = avg_sq / 1.5
        elif avg_sq <= 6.0:
            qty_score = 1.0
        else:
            qty_score = _clamp(1.0 - (avg_sq - 6.0) / 8.0)
        sq_eng = 0.55 * used_rate + 0.45 * qty_score

    # 6. Pacing (snappy pen-and-paper length: ideal 7-16 plies)
    plies = strong.avg_plies
    if 7.0 <= plies <= 16.0:
        pacing = 1.0
    elif plies < 7.0:
        pacing = _clamp((plies - 3.0) / 4.0)
    else:
        pacing = _clamp(1.0 - (plies - 16.0) / 20.0)

    # 7. Pen & paper simplicity
    simplicity = rules.pen_and_paper_score()

    # Weighted composite (scaled 0..100) — emphasizes Chess-like balance & skill over raw zero-draw
    # Moderate draws (<= 25%) are lightly forgiven like Chess; high balance + high skill rewarded strongly.
    chess_decisiveness = _clamp((1.0 - weighted_draw) / 0.80)
    composite = (
        0.20 * chess_decisiveness
        + 0.27 * balance
        + 0.22 * skill
        + 0.10 * drama
        + 0.08 * sq_eng
        + 0.04 * pacing
        + 0.09 * simplicity
    )

    # Symmetry agency penalty: both X and O should have equal fun & access to squares!
    if not rules.is_symmetric_agency:
        composite -= 0.14

    # Solved-game penalty: a completely solved forced draw or forced 1st/2nd player win
    # defeats the primary design goal of escaping classic solved Tris.
    if exact_verdict == "FORCED_DRAW":
        composite -= 0.22
    elif exact_verdict in ("X_FORCED_WIN", "O_FORCED_WIN"):
        composite -= 0.18
    elif exact_verdict == "STOCHASTIC_EXACT" and rules.board_size == 3:
        composite -= 0.04

    return {
        "decisiveness_score": round(decisiveness, 3),
        "balance_score": round(balance, 3),
        "skill_score": round(skill, 3),
        "drama_score": round(drama, 3),
        "square_engagement_score": round(sq_eng, 3),
        "pacing_score": round(pacing, 3),
        "overall_score": round(_clamp(composite) * 100.0, 2),
    }


def evaluate_variant_screening(rules: GameRules, seed: int = 1000) -> VariantReport:
    """Run Stage 1 (exact probe) + Stage 2 (screening tournament) on a single variant."""
    from tic_tac_square.solver import solve_variant_exact

    # Stage 1: Exact solver (full exact for 3x3; shallow forced-win probe for 4x4)
    if rules.board_size == 3:
        exact = solve_variant_exact(rules, max_nodes=350_000)
    elif rules.board_size == 4:
        exact = solve_variant_exact(rules, max_nodes=80_000, max_depth=8)
    else:
        exact = solve_variant_exact(rules, max_nodes=30_000, max_depth=6)

    # Depth calibrated to branching factor; gravity has small branching factor (4-5 cols)
    if rules.board_size == 3:
        ab_depth = 4
    elif rules.gravity:
        ab_depth = 4 if rules.board_size == 4 else 3
    elif rules.board_size == 4:
        ab_depth = 3
    else:
        ab_depth = 2
    n_strong = 48 if (rules.board_size <= 4 or rules.gravity) else 32
    n_tact = 60
    n_skill = 36

    # Ply-0 opening diversity among near-optimal moves (keeps O defensive play accurate!)
    strong_agent = AlphaBetaAgent(depth=ab_depth, top_k_noise=0.01, opening_random_plies=1)
    strong_pure = AlphaBetaAgent(depth=ab_depth, top_k_noise=0.0, opening_random_plies=0)
    tactical = TacticalAgent(noise=0.05)
    rnd = RandomAgent()

    strong_stats = simulate_series(
        rules, strong_agent, strong_agent, n_games=n_strong, seed=seed, track_drama=True
    )
    tactical_stats = simulate_series(
        rules, tactical, tactical, n_games=n_tact, seed=seed + 17, track_drama=False
    )
    svt = simulate_skill_match(rules, strong_pure, tactical, n_games=n_skill, seed=seed + 31)
    tvr = simulate_skill_match(rules, tactical, rnd, n_games=n_skill, seed=seed + 53)

    scores = compute_scores(rules, strong_stats, tactical_stats, svt, tvr, exact.verdict)

    return VariantReport(
        variant_id=rules.id,
        name=rules.name,
        category=rules.category,
        board_size=rules.board_size,
        win_length=rules.win_length,
        square_role=rules.square_role,
        square_placement=rules.square_placement,
        square_mode=rules.square_mode,
        is_symmetric_agency=rules.is_symmetric_agency,
        gravity=rules.gravity,
        first_move_is_square=rules.first_move_is_square,
        pen_and_paper_score=rules.pen_and_paper_score(),
        exact_verdict=exact.verdict,
        exact_value_x=exact.game_value_x,
        strong_stats=asdict(strong_stats),
        tactical_stats=asdict(tactical_stats),
        strong_vs_tactical=svt,
        tactical_vs_random=tvr,
        **scores,
    )


def evaluate_variant_mcts_deep(rules: GameRules, seed: int = 5000) -> dict:
    """Deep MCTS verification tournament for finalist variants and key prototypes."""
    iters = 320 if rules.board_size <= 4 else 200
    mcts = MCTSAgent(iterations=iters, c_explore=1.35, tactical_rollout=True)
    tact = TacticalAgent(noise=0.04)

    n_self = 40
    n_vs_tact = 24
    sp = simulate_series(rules, mcts, mcts, n_games=n_self, seed=seed, track_drama=True)
    mvt = simulate_skill_match(rules, mcts, tact, n_games=n_vs_tact, seed=seed + 19)

    return {
        "variant_id": rules.id,
        "name": rules.name,
        "mcts_iterations": iters,
        "mcts_selfplay": asdict(sp),
        "mcts_vs_tactical": mvt,
    }
