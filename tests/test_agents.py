"""Tests for exact solver, AI agents, and RL self-play."""

import random

from tic_tac_square.agents import AlphaBetaAgent, MCTSAgent, RandomAgent, TacticalAgent
from tic_tac_square.engine import PLAYER_X, apply_move, new_game
from tic_tac_square.rl import train_selfplay_rl
from tic_tac_square.rules import get_variant_map
from tic_tac_square.solver import solve_variant_exact


def test_exact_solver_classic_3x3_is_draw():
    rules = get_variant_map()["classic_3x3"]
    res = solve_variant_exact(rules, max_nodes=100_000)
    assert res.solved_exact
    assert res.game_value_x == 0.0
    assert res.verdict == "FORCED_DRAW"


def test_exact_solver_stochastic_3x3():
    rules = get_variant_map()["proto_3x3_d6_wild"]
    res = solve_variant_exact(rules, max_nodes=250_000)
    assert res.solved_exact
    assert res.verdict == "STOCHASTIC_EXACT"
    assert res.game_value_x is not None
    assert -1.0 <= res.game_value_x <= 1.0


def test_alphabeta_and_mcts_beat_random():
    rules = get_variant_map()["4x4k4_p2_wild_empty"]
    rng = random.Random(7)
    ab = AlphaBetaAgent(depth=2)
    mcts = MCTSAgent(iterations=60)
    rnd = RandomAgent()

    ab_wins = 0
    for _ in range(6):
        st = new_game(rules, rng)
        while not st.is_terminal:
            mv = ab.select_move(st, rng) if st.current_player == PLAYER_X else rnd.select_move(st, rng)
            st = apply_move(st, mv, rng=rng, inplace=True)
        if st.winner == PLAYER_X:
            ab_wins += 1
    assert ab_wins >= 4

    mcts_wins = 0
    for _ in range(4):
        st = new_game(rules, rng)
        while not st.is_terminal:
            mv = mcts.select_move(st, rng) if st.current_player == PLAYER_X else rnd.select_move(st, rng)
            st = apply_move(st, mv, rng=rng, inplace=True)
        if st.winner == PLAYER_X:
            mcts_wins += 1
    assert mcts_wins >= 3


def test_rl_selfplay_smoke():
    rules = get_variant_map()["3x3_p1_wild_empty"]
    _, summary = train_selfplay_rl(rules, episodes=40, seed=1, eval_every=20)
    assert summary.episodes == 40
    assert len(summary.eval_checkpoints) == 2
    assert summary.final_vs_random_score >= 0.5
