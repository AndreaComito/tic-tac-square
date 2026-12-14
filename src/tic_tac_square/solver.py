"""Exact game-theoretic solver with D4 dihedral symmetry canonicalization.

Solves all 3x3 deterministic variants to 100% mathematical optimality,
solves 3x3 stochastic variants via Exact Expectiminimax, and runs bounded
shallow forced-win probes on larger boards (4x4 / 5x5).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from tic_tac_square.engine import (
    MOVE_OWN,
    MOVE_SQUARE,
    PLAYER_O,
    PLAYER_X,
    GameState,
    apply_move,
    legal_moves,
    new_game,
)
from tic_tac_square.rules import GameRules


@lru_cache(maxsize=8)
def _d4_permutations(n: int) -> tuple[tuple[int, ...], ...]:
    """All 8 dihedral symmetries (rotations & reflections) of an n x n grid."""
    perms: list[tuple[int, ...]] = []
    for rot in range(4):
        for flip in (False, True):
            perm: list[int] = []
            for r in range(n):
                for c in range(n):
                    rr, cc = r, c
                    if flip:
                        cc = n - 1 - cc
                    for _ in range(rot):
                        rr, cc = cc, n - 1 - rr
                    perm.append(rr * n + cc)
            perms.append(tuple(perm))
    return tuple(perms)


def canonical_board_tuple(board: list[int], n: int, gravity: bool = False) -> tuple[int, ...]:
    """Return lexicographically minimal symmetry-equivalent board tuple."""
    if gravity:
        # Only horizontal mirror preserves gravity
        ident = tuple(board)
        flipped = tuple(board[r * n + (n - 1 - c)] for r in range(n) for c in range(n))
        return ident if ident <= flipped else flipped
    best: tuple[int, ...] | None = None
    for perm in _d4_permutations(n):
        cand = tuple(board[i] for i in perm)
        if best is None or cand < best:
            best = cand
    return best  # type: ignore[return-value]


def canonical_state_key(state: GameState) -> tuple:
    """Symmetry-invariant state key for exact transposition tables."""
    c_board = canonical_board_tuple(state.board, state.rules.board_size, gravity=state.rules.gravity)
    mode = state.rules.square_mode
    if mode == "personal_pool":
        pool_key = (state.squares_x_left, state.squares_o_left)
    elif mode == "shared_pool":
        pool_key = (state.shared_squares_left,)
    elif mode == "cooldown":
        pool_key = (state.last_move_was_square,)
    elif mode == "cadence":
        pool_key = (state.plies % state.rules.cadence_n,)
    elif mode == "die_forced":
        pool_key = (state.forced_piece,)
    else:
        pool_key = ()
    if state.rules.square_role == "line_clear":
        return (c_board, state.current_player, pool_key, state.plies)
    return (c_board, state.current_player, pool_key)


@dataclass
class ExactSolveResult:
    variant_id: str
    solved_exact: bool
    game_value_x: float | None  # +1 X win, 0 draw, -1 O win (or expected value in [-1, 1])
    verdict: str  # "X_FORCED_WIN", "O_FORCED_WIN", "FORCED_DRAW", "STOCHASTIC_EXACT", "UNSOLVED_DEEP"
    nodes_explored: int
    tt_size: int
    best_opening_moves: list[tuple[int, int]]


def solve_variant_exact(
    rules: GameRules,
    max_nodes: int = 350_000,
    max_depth: int | None = None,
) -> ExactSolveResult:
    """Attempt exact game-theoretic solution (Alpha-Beta or Expectiminimax) with D4 symmetry."""
    root = new_game(rules, rng=None)
    if rules.is_stochastic:
        return _solve_stochastic_exact(rules, root, max_nodes=max_nodes)
    return _solve_deterministic_exact(rules, root, max_nodes=max_nodes, max_depth=max_depth)


def _solve_deterministic_exact(
    rules: GameRules,
    root: GameState,
    max_nodes: int,
    max_depth: int | None,
) -> ExactSolveResult:
    # Transposition table: key -> (flag, value) where flag: 0=EXACT, -1=UPPER, 1=LOWER
    tt: dict[tuple, tuple[int, int]] = {}
    nodes = 0
    aborted = False
    n = rules.board_size
    center = (n - 1) / 2.0

    def move_sort_key(mv: tuple[int, int]) -> float:
        r, c = divmod(mv[1], n)
        return abs(r - center) + abs(c - center) + (0.2 if mv[0] == MOVE_SQUARE else 0.0)

    def negamax(state: GameState, alpha: int, beta: int, depth_rem: int) -> int:
        nonlocal nodes, aborted
        if aborted:
            return 0
        nodes += 1
        if nodes > max_nodes:
            aborted = True
            return 0

        me = state.current_player
        if state.winner is not None:
            if state.winner == 0:
                return 0
            return 1 if state.winner == me else -1

        if depth_rem <= 0:
            aborted = True
            return 0

        key = canonical_state_key(state)
        orig_alpha = alpha
        entry = tt.get(key)
        if entry is not None:
            flag, val = entry
            if flag == 0:
                return val
            if flag == 1:
                alpha = max(alpha, val)
            elif flag == -1:
                beta = min(beta, val)
            if alpha >= beta:
                return val

        moves = sorted(legal_moves(state), key=move_sort_key)
        if not moves:
            return 0

        best = -2
        for mv in moves:
            nxt = apply_move(state, mv, rng=None)
            if nxt.winner == me:
                best = 1
                break
            val = -negamax(nxt, -beta, -alpha, depth_rem - 1)
            if aborted:
                return 0
            if val > best:
                best = val
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break

        if not aborted:
            if best <= orig_alpha:
                tt[key] = (-1, best)
            elif best >= beta:
                tt[key] = (1, best)
            else:
                tt[key] = (0, best)
        return best

    depth_limit = max_depth if max_depth is not None else rules.max_plies + 2
    val = negamax(root, -1, 1, depth_limit)

    if aborted:
        return ExactSolveResult(
            variant_id=rules.id,
            solved_exact=False,
            game_value_x=None,
            verdict="UNSOLVED_DEEP",
            nodes_explored=nodes,
            tt_size=len(tt),
            best_opening_moves=[],
        )

    # Identify optimal opening moves (up to symmetry representatives)
    best_openings: list[tuple[int, int]] = []
    seen_boards: set[tuple] = set()
    for mv in legal_moves(root):
        nxt = apply_move(root, mv, rng=None)
        ck = canonical_state_key(nxt)
        if ck in seen_boards:
            continue
        seen_boards.add(ck)
        if nxt.winner == PLAYER_X:
            mv_val = 1
        elif nxt.winner == PLAYER_O:
            mv_val = -1
        elif nxt.winner == 0:
            mv_val = 0
        else:
            mv_val = -negamax(nxt, -1, 1, depth_limit - 1)
        if not aborted and mv_val == val:
            best_openings.append(mv)

    verdict = "X_FORCED_WIN" if val == 1 else ("O_FORCED_WIN" if val == -1 else "FORCED_DRAW")
    return ExactSolveResult(
        variant_id=rules.id,
        solved_exact=True,
        game_value_x=float(val),
        verdict=verdict,
        nodes_explored=nodes,
        tt_size=len(tt),
        best_opening_moves=best_openings,
    )


def _solve_stochastic_exact(
    rules: GameRules,
    root: GameState,
    max_nodes: int,
) -> ExactSolveResult:
    """Exact Expectiminimax with D4 symmetry memoization (feasible for 3x3 stochastic)."""
    memo: dict[tuple, float] = {}
    nodes = 0
    aborted = False
    p = rules.forced_prob

    def chance_val(state: GameState) -> float:
        nonlocal nodes, aborted
        if aborted:
            return 0.0
        if state.winner is not None:
            if state.winner == 0:
                return 0.0
            return 1.0 if state.winner == state.current_player else -1.0

        st_own = state.clone()
        st_own.forced_piece = MOVE_OWN
        v_own = decision_val(st_own)
        if aborted:
            return 0.0

        st_sq = state.clone()
        st_sq.forced_piece = MOVE_SQUARE
        if not legal_moves(st_sq):
            return v_own
        v_sq = decision_val(st_sq)
        return (1.0 - p) * v_own + p * v_sq

    def decision_val(state: GameState) -> float:
        nonlocal nodes, aborted
        if aborted:
            return 0.0
        nodes += 1
        if nodes > max_nodes:
            aborted = True
            return 0.0

        me = state.current_player
        if state.winner is not None:
            if state.winner == 0:
                return 0.0
            return 1.0 if state.winner == me else -1.0

        key = canonical_state_key(state)
        if key in memo:
            return memo[key]

        moves = legal_moves(state)
        if not moves:
            return 0.0

        best = -2.0
        seen_next: set[tuple] = set()
        for mv in moves:
            nxt = apply_move(state, mv, rng=None)
            ck = canonical_state_key(nxt)
            if ck in seen_next:
                continue
            seen_next.add(ck)
            if nxt.winner == me:
                best = 1.0
                break
            elif nxt.winner == -me:
                val = -1.0
            elif nxt.winner == 0:
                val = 0.0
            else:
                val = -chance_val(nxt)
            if aborted:
                return 0.0
            if val > best:
                best = val
            if best >= 1.0 - 1e-12:
                break

        if not aborted:
            memo[key] = best
        return best

    val = chance_val(root)
    if aborted:
        return ExactSolveResult(
            variant_id=rules.id,
            solved_exact=False,
            game_value_x=None,
            verdict="UNSOLVED_DEEP",
            nodes_explored=nodes,
            tt_size=len(memo),
            best_opening_moves=[],
        )

    return ExactSolveResult(
        variant_id=rules.id,
        solved_exact=True,
        game_value_x=round(val, 4),
        verdict="STOCHASTIC_EXACT",
        nodes_explored=nodes,
        tt_size=len(memo),
        best_opening_moves=[],
    )
