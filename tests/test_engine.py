"""Unit tests for the Tic-Tac-Square rules catalog and game engine."""

import random

from tic_tac_square.engine import (
    EMPTY,
    MOVE_OWN,
    MOVE_SQUARE,
    PLAYER_O,
    PLAYER_X,
    SQUARE,
    apply_move,
    get_winning_lines,
    legal_moves,
    new_game,
)
from tic_tac_square.rules import GameRules, build_variant_catalog, get_variant_map


def test_catalog_unique_ids_and_valid():
    catalog = build_variant_catalog()
    assert len(catalog) >= 40
    ids = [v.id for v in catalog]
    assert len(ids) == len(set(ids))
    for v in catalog:
        assert v.board_size in (3, 4, 5)
        assert 3 <= v.win_length <= v.board_size
        assert 0.0 <= v.pen_and_paper_score() <= 1.0


def test_winning_lines_counts():
    assert len(get_winning_lines(3, 3)) == 8
    assert len(get_winning_lines(4, 4)) == 10
    # 4x4 k=3: 4*2 rows + 4*2 cols + 4 (main diag x2 + 2 off-diags) * 2 = 8+8+8 = 24
    assert len(get_winning_lines(4, 3)) == 24
    # 5x5 k=4: 5*2 + 5*2 + 4*2 = 28
    assert len(get_winning_lines(5, 4)) == 28


def test_wildcard_requires_own_piece():
    rules = GameRules(
        id="t",
        name="t",
        category="t",
        description="t",
        board_size=3,
        win_length=3,
        square_role="wildcard",
        square_placement="empty_only",
        square_mode="personal_pool",
        squares_x=3,
        squares_o=3,
    )
    st = new_game(rules)
    st = apply_move(st, (MOVE_SQUARE, 0))  # X puts □
    st = apply_move(st, (MOVE_SQUARE, 1))  # O puts □
    st = apply_move(st, (MOVE_SQUARE, 2))  # X puts □ -> pure □ line should NOT win!
    assert st.winner is None
    st = apply_move(st, (MOVE_OWN, 3))  # O at (1,0)
    st = apply_move(st, (MOVE_OWN, 4))  # X at (1,1)
    st = apply_move(st, (MOVE_OWN, 6))  # O at (2,0) -> col 0 is □, O, O -> O wins!
    assert st.winner == PLAYER_O


def test_wildcard_pure_win():
    rules = GameRules(
        id="t",
        name="t",
        category="t",
        description="t",
        board_size=3,
        win_length=3,
        square_role="wildcard_pure_win",
        square_placement="empty_only",
        square_mode="shared_pool",
        shared_squares=3,
    )
    st = new_game(rules)
    st = apply_move(st, (MOVE_SQUARE, 0))
    st = apply_move(st, (MOVE_SQUARE, 1))
    st = apply_move(st, (MOVE_SQUARE, 2))
    assert st.winner == PLAYER_X


def test_misere_square_loses():
    rules = GameRules(
        id="t",
        name="t",
        category="t",
        description="t",
        board_size=3,
        win_length=3,
        square_role="misere_square",
        square_placement="empty_only",
        square_mode="shared_pool",
        shared_squares=3,
    )
    st = new_game(rules)
    st = apply_move(st, (MOVE_SQUARE, 0))
    st = apply_move(st, (MOVE_SQUARE, 1))
    st = apply_move(st, (MOVE_SQUARE, 2))  # X completes 3 squares -> X loses, O wins!
    assert st.winner == PLAYER_O


def test_overwrite_opponent_only_and_no_win_on_square_turn():
    rules = GameRules(
        id="t",
        name="t",
        category="t",
        description="t",
        board_size=3,
        win_length=3,
        square_role="wildcard",
        square_placement="overwrite_opponent_only",
        square_mode="personal_pool",
        squares_x=2,
        squares_o=2,
        no_win_on_square_turn=True,
    )
    st = new_game(rules)
    # Ply 0: no opponent pieces on board, so no square moves yet
    assert all(m[0] == MOVE_OWN for m in legal_moves(st))
    st = apply_move(st, (MOVE_OWN, 0))  # X at 0
    st = apply_move(st, (MOVE_OWN, 1))  # O at 1
    st = apply_move(st, (MOVE_OWN, 2))  # X at 2
    st = apply_move(st, (MOVE_OWN, 4))  # O at 4
    # Now X has 0 and 2, O has 1 and 4. Boxing cell 1 would make X-□-X (instant win for X) -> ILLEGAL!
    moves = legal_moves(st)
    assert (MOVE_SQUARE, 1) not in moves
    assert (MOVE_SQUARE, 4) in moves


def test_line_clear_eraser():
    rules = get_variant_map()["proto_4x4k3_eraser"]
    st = new_game(rules)
    st = apply_move(st, (MOVE_SQUARE, 0))
    st = apply_move(st, (MOVE_SQUARE, 1))
    st = apply_move(st, (MOVE_SQUARE, 2))  # 3 squares in row 0 -> erased!
    assert st.board[0] == EMPTY and st.board[1] == EMPTY and st.board[2] == EMPTY
    assert st.clears_triggered == 1
    assert st.shared_squares_left == 4


def test_cooldown_and_cadence():
    v_cool = get_variant_map()["4x4k4_cooldown_wild"]
    st = new_game(v_cool)
    st = apply_move(st, (MOVE_SQUARE, 0))
    # Next turn cannot play square
    assert all(m[0] == MOVE_OWN for m in legal_moves(st))
    st = apply_move(st, (MOVE_OWN, 1))
    # Turn after can play square again
    assert any(m[0] == MOVE_SQUARE for m in legal_moves(st))

    v_cad = get_variant_map()["4x4k4_cadence3_wild"]
    st = new_game(v_cad)
    assert all(m[0] == MOVE_OWN for m in legal_moves(st))  # ply 1
    st = apply_move(st, (MOVE_OWN, 0))
    assert all(m[0] == MOVE_OWN for m in legal_moves(st))  # ply 2
    st = apply_move(st, (MOVE_OWN, 1))
    assert all(m[0] == MOVE_SQUARE for m in legal_moves(st))  # ply 3 forced square!


def test_random_playouts_all_variants():
    """Smoke-test every variant in the catalog with random playouts."""
    rng = random.Random(42)
    for rules in build_variant_catalog():
        for _ in range(3):
            st = new_game(rules, rng)
            steps = 0
            while not st.is_terminal:
                moves = legal_moves(st)
                assert moves, f"No legal moves in non-terminal state for {rules.id}"
                st = apply_move(st, rng.choice(moves), rng=rng)
                steps += 1
                assert steps <= rules.max_plies + 1
            assert st.winner in (PLAYER_X, PLAYER_O, 0)
