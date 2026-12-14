"""Fast game engine for all Tic-Tac-Square variants."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import random
from typing import Iterable

from tic_tac_square.rules import GameRules

EMPTY = 0
PLAYER_X = 1
PLAYER_O = -1
SQUARE = 2

MOVE_OWN = 0
MOVE_SQUARE = 1

Move = tuple[int, int]  # (MOVE_OWN | MOVE_SQUARE, cell_index)


@lru_cache(maxsize=32)
def get_winning_lines(board_size: int, win_length: int) -> tuple[tuple[int, ...], ...]:
    """Precompute all k-length horizontal, vertical, and diagonal index tuples."""
    n = board_size
    k = win_length
    lines: list[tuple[int, ...]] = []
    directions = ((0, 1), (1, 0), (1, 1), (1, -1))
    for r in range(n):
        for c in range(n):
            for dr, dc in directions:
                end_r = r + (k - 1) * dr
                end_c = c + (k - 1) * dc
                if 0 <= end_r < n and 0 <= end_c < n:
                    line = tuple((r + i * dr) * n + (c + i * dc) for i in range(k))
                    lines.append(line)
    return tuple(lines)


@lru_cache(maxsize=32)
def get_lines_by_cell(board_size: int, win_length: int) -> tuple[tuple[tuple[int, ...], ...], ...]:
    """Map each cell index to the winning lines passing through it."""
    lines = get_winning_lines(board_size, win_length)
    by_cell: list[list[tuple[int, ...]]] = [[] for _ in range(board_size * board_size)]
    for line in lines:
        for idx in line:
            by_cell[idx].append(line)
    return tuple(tuple(cell_lines) for cell_lines in by_cell)


@dataclass(slots=True)
class GameState:
    """Self-contained state of a Tic-Tac-Square game."""

    rules: GameRules
    board: list[int]
    current_player: int  # PLAYER_X (1) or PLAYER_O (-1)
    squares_x_left: int
    squares_o_left: int
    shared_squares_left: int
    last_move_was_square: bool
    plies: int
    winner: int | None  # None = ongoing, 1 = X, -1 = O, 0 = draw
    forced_piece: int | None  # None = free/unresolved, MOVE_OWN or MOVE_SQUARE
    squares_played: int
    overwrites_played: int
    clears_triggered: int

    def clone(self) -> GameState:
        return GameState(
            rules=self.rules,
            board=self.board.copy(),
            current_player=self.current_player,
            squares_x_left=self.squares_x_left,
            squares_o_left=self.squares_o_left,
            shared_squares_left=self.shared_squares_left,
            last_move_was_square=self.last_move_was_square,
            plies=self.plies,
            winner=self.winner,
            forced_piece=self.forced_piece,
            squares_played=self.squares_played,
            overwrites_played=self.overwrites_played,
            clears_triggered=self.clears_triggered,
        )

    @property
    def is_terminal(self) -> bool:
        return self.winner is not None

    def state_key(self) -> tuple:
        """Compact hashable key for transposition tables & tabular RL."""
        mode = self.rules.square_mode
        if mode == "personal_pool":
            pool_key = (self.squares_x_left, self.squares_o_left)
        elif mode == "shared_pool":
            pool_key = (self.shared_squares_left,)
        elif mode == "cooldown":
            pool_key = (self.last_move_was_square,)
        elif mode == "cadence":
            pool_key = (self.plies % self.rules.cadence_n,)
        elif mode == "die_forced":
            pool_key = (self.forced_piece,)
        else:
            pool_key = ()
        # Note: for line_clear, plies also matters near max_plies, keep compact otherwise
        if self.rules.square_role == "line_clear":
            return (tuple(self.board), self.current_player, pool_key, self.plies)
        return (tuple(self.board), self.current_player, pool_key)


def new_game(rules: GameRules, rng: random.Random | None = None) -> GameState:
    """Create the initial state for the given rules."""
    n = rules.board_size
    board = [EMPTY] * (n * n)
    if rules.center_starts_square and n % 2 == 1:
        board[(n * n) // 2] = SQUARE
    state = GameState(
        rules=rules,
        board=board,
        current_player=PLAYER_X,
        squares_x_left=rules.squares_x,
        squares_o_left=rules.squares_o,
        shared_squares_left=rules.shared_squares,
        last_move_was_square=False,
        plies=0,
        winner=None,
        forced_piece=None,
        squares_played=0,
        overwrites_played=0,
        clears_triggered=0,
    )
    if rules.is_stochastic and rng is not None:
        resolve_chance(state, rng)
    return state


def _empty_playable_cells(state: GameState) -> list[int]:
    """Return playable empty cells (lowest empty per column if gravity=True, else all empty)."""
    board = state.board
    if not state.rules.gravity:
        return [i for i, v in enumerate(board) if v == EMPTY]
    n = state.rules.board_size
    out: list[int] = []
    for c in range(n):
        for r in range(n - 1, -1, -1):
            idx = r * n + c
            if board[idx] == EMPTY:
                out.append(idx)
                break
    return out


def _square_candidate_cells(state: GameState) -> list[int]:
    """Cells where a square could geometrically be placed before no_win check."""
    if state.rules.first_move_is_square and state.plies == 0:
        return _empty_playable_cells(state)

    placement = state.rules.square_placement
    board = state.board
    opp = -state.current_player
    if placement == "empty_only":
        return _empty_playable_cells(state)
    if placement == "overwrite_any":
        if state.rules.gravity:
            empties = _empty_playable_cells(state)
            occ = [i for i, v in enumerate(board) if v == PLAYER_X or v == PLAYER_O]
            return empties + occ
        return [i for i, v in enumerate(board) if v != SQUARE]
    if placement == "overwrite_opponent":
        if state.rules.gravity:
            empties = _empty_playable_cells(state)
            occ = [i for i, v in enumerate(board) if v == opp]
            return empties + occ
        return [i for i, v in enumerate(board) if v == EMPTY or v == opp]
    if placement == "overwrite_piece_only":
        return [i for i, v in enumerate(board) if v == PLAYER_X or v == PLAYER_O]
    if placement == "overwrite_opponent_only":
        return [i for i, v in enumerate(board) if v == opp]
    raise ValueError(f"Unknown square_placement: {placement}")


def _can_attempt_square(state: GameState) -> tuple[bool, bool]:
    """Return (can_play_square, must_play_square) ignoring cell availability."""
    rules = state.rules
    if rules.first_move_is_square and state.plies == 0:
        return (True, True)
    if rules.square_role == "none" or rules.square_mode == "none":
        return (False, False)
    if rules.no_square_first_move and state.plies == 0:
        return (False, False)

    mode = rules.square_mode
    if mode == "personal_pool":
        left = state.squares_x_left if state.current_player == PLAYER_X else state.squares_o_left
        return (left > 0, False)
    if mode == "shared_pool":
        return (state.shared_squares_left > 0, False)
    if mode == "cooldown":
        return (not state.last_move_was_square, False)
    if mode == "cadence":
        # 1-indexed move number (plies + 1) divisible by cadence_n -> forced square
        if (state.plies + 1) % rules.cadence_n == 0:
            return (True, True)
        return (False, False)
    if mode == "die_forced":
        if state.forced_piece == MOVE_SQUARE:
            return (True, True)
        if state.forced_piece == MOVE_OWN:
            return (False, False)
        # Unresolved chance node: allow both if inspected directly
        return (True, False)
    raise ValueError(f"Unknown square_mode: {mode}")


def resolve_chance(state: GameState, rng: random.Random) -> int | None:
    """Resolve stochastic die/coin flip for the current turn if needed."""
    if state.is_terminal or not state.rules.is_stochastic:
        state.forced_piece = None
        return None
    if state.rules.no_square_first_move and state.plies == 0:
        state.forced_piece = MOVE_OWN
        return MOVE_OWN
    roll = rng.random()
    if roll < state.rules.forced_prob and _square_candidate_cells(state):
        state.forced_piece = MOVE_SQUARE
    else:
        state.forced_piece = MOVE_OWN
    return state.forced_piece


def _line_matches_player(board: list[int], line: tuple[int, ...], player: int, role: str) -> bool:
    """Check if `line` is a winning line for `player` under `role`."""
    if role in ("none", "wall", "line_clear"):
        for idx in line:
            if board[idx] != player:
                return False
        return True

    if role == "wildcard_single":
        sq = 0
        for idx in line:
            v = board[idx]
            if v == player:
                continue
            if v == SQUARE:
                sq += 1
                if sq > 1:
                    return False
            else:
                return False
        return True

    # wildcard, wildcard_pure_win, misere_square (mixed check)
    own = 0
    for idx in line:
        v = board[idx]
        if v == player:
            own += 1
        elif v != SQUARE:
            return False
    return own >= 1


def _has_pure_square_line(board: list[int], lines: Iterable[tuple[int, ...]]) -> list[tuple[int, ...]]:
    pure: list[tuple[int, ...]] = []
    for line in lines:
        if all(board[idx] == SQUARE for idx in line):
            pure.append(line)
    return pure


def check_winner_after_move(
    board: list[int],
    rules: GameRules,
    cell: int,
    mover: int,
    kind: int,
) -> tuple[int | None, list[int]]:
    """Evaluate win/clear effects localized to lines passing through `cell`.

    Returns (winner_or_None, cleared_cells_list).
    """
    role = rules.square_role
    cell_lines = get_lines_by_cell(rules.board_size, rules.win_length)[cell]

    if role == "line_clear":
        cleared: list[int] = []
        if kind == MOVE_SQUARE:
            pure_lines = _has_pure_square_line(board, cell_lines)
            if pure_lines:
                cleared_set: set[int] = set()
                for line in pure_lines:
                    cleared_set.update(line)
                cleared = sorted(cleared_set)
                return (None, cleared)
        # Check normal wins for mover (and opponent just in case)
        for line in cell_lines:
            if _line_matches_player(board, line, mover, role):
                return (mover, [])
        return (None, [])

    if role == "misere_square" and kind == MOVE_SQUARE:
        if _has_pure_square_line(board, cell_lines):
            return (-mover, [])

    if role == "wildcard_pure_win" and kind == MOVE_SQUARE:
        if _has_pure_square_line(board, cell_lines):
            return (mover, [])

    mover_wins = False
    opp_wins = False
    opp = -mover
    for line in cell_lines:
        if not mover_wins and _line_matches_player(board, line, mover, role):
            mover_wins = True
        if kind == MOVE_SQUARE and not opp_wins and _line_matches_player(board, line, opp, role):
            opp_wins = True

    if mover_wins:
        return (mover, [])
    if opp_wins:
        return (opp, [])
    return (None, [])


def _square_move_would_win_for_mover(state: GameState, cell: int) -> bool:
    """Fast check used when rules.no_win_on_square_turn is True."""
    board = state.board
    prev = board[cell]
    board[cell] = SQUARE
    winner, _ = check_winner_after_move(board, state.rules, cell, state.current_player, MOVE_SQUARE)
    board[cell] = prev
    return winner == state.current_player


def legal_moves(state: GameState) -> list[Move]:
    """Generate all legal moves for the current state."""
    if state.is_terminal:
        return []

    rules = state.rules
    can_sq, must_sq = _can_attempt_square(state)
    moves: list[Move] = []

    sq_moves: list[Move] = []
    if can_sq:
        candidates = _square_candidate_cells(state)
        if rules.no_win_on_square_turn:
            for idx in candidates:
                if not _square_move_would_win_for_mover(state, idx):
                    sq_moves.append((MOVE_SQUARE, idx))
        else:
            sq_moves = [(MOVE_SQUARE, idx) for idx in candidates]

    if must_sq and sq_moves:
        return sq_moves

    # Own-piece moves (respecting gravity if enabled)
    own_moves = [(MOVE_OWN, i) for i in _empty_playable_cells(state)]
    moves.extend(own_moves)
    moves.extend(sq_moves)
    return moves


def apply_move(
    state: GameState,
    move: Move,
    rng: random.Random | None = None,
    inplace: bool = False,
) -> GameState:
    """Apply `move` and return the resulting GameState (cloned unless inplace=True)."""
    nxt = state if inplace else state.clone()
    kind, cell = move
    rules = nxt.rules
    mover = nxt.current_player

    if kind == MOVE_OWN:
        nxt.board[cell] = mover
        nxt.last_move_was_square = False
    else:
        is_opening_seed = rules.first_move_is_square and nxt.plies == 0
        was_occupied = nxt.board[cell] in (PLAYER_X, PLAYER_O)
        nxt.board[cell] = SQUARE
        nxt.last_move_was_square = not is_opening_seed
        nxt.squares_played += 1
        if was_occupied:
            nxt.overwrites_played += 1
        if not is_opening_seed:
            if rules.square_mode == "personal_pool":
                if mover == PLAYER_X:
                    nxt.squares_x_left -= 1
                else:
                    nxt.squares_o_left -= 1
            elif rules.square_mode == "shared_pool":
                nxt.shared_squares_left -= 1

    nxt.plies += 1
    nxt.forced_piece = None

    winner, cleared = check_winner_after_move(nxt.board, rules, cell, mover, kind)
    if cleared:
        for idx in cleared:
            nxt.board[idx] = EMPTY
        nxt.clears_triggered += 1
        # Reusable squares on erase (up to initial shared pool cap)
        if rules.square_mode == "shared_pool":
            nxt.shared_squares_left = min(
                rules.shared_squares, nxt.shared_squares_left + len(cleared)
            )
        elif rules.square_mode == "personal_pool":
            if mover == PLAYER_X:
                nxt.squares_x_left = min(rules.squares_x, nxt.squares_x_left + 1)
            else:
                nxt.squares_o_left = min(rules.squares_o, nxt.squares_o_left + 1)

    if winner is not None:
        nxt.winner = winner
        return nxt

    if nxt.plies >= rules.max_plies:
        nxt.winner = 0
        return nxt

    # Switch turn
    nxt.current_player = -mover

    # Resolve next chance node if stochastic and rng provided
    if rules.is_stochastic and rng is not None:
        resolve_chance(nxt, rng)

    # Check if next player has any legal move; if not, it's a draw
    if not legal_moves(nxt):
        nxt.winner = 0

    return nxt
