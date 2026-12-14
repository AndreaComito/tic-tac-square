"""AI agents for Tic-Tac-Square: Random, Tactical, Alpha-Beta/Expectiminimax, and MCTS."""

from __future__ import annotations

import math
import random
from typing import Protocol

from tic_tac_square.engine import (
    EMPTY,
    MOVE_OWN,
    MOVE_SQUARE,
    PLAYER_O,
    PLAYER_X,
    SQUARE,
    GameState,
    Move,
    apply_move,
    get_winning_lines,
    legal_moves,
)


class Agent(Protocol):
    name: str

    def select_move(self, state: GameState, rng: random.Random) -> Move: ...


def evaluate_state(state: GameState, perspective: int) -> float:
    """Fast, rule-aware static board evaluation in [-1.0, 1.0] from `perspective`'s view."""
    if state.winner is not None:
        if state.winner == 0:
            return 0.0
        return 1.0 if state.winner == perspective else -1.0

    rules = state.rules
    board = state.board
    n = rules.board_size
    k = rules.win_length
    role = rules.square_role
    lines = get_winning_lines(n, k)
    opp = -perspective

    score = 0.0
    # Weight scales exponentially with how close a line is to k
    weights = [0.0] + [float(4.5 ** (i - 1)) for i in range(1, k)]

    is_wild = role in ("wildcard", "wildcard_pure_win", "wildcard_single", "misere_square")
    mover = state.current_player
    mover_immediate_win = False
    other_immediate_threats = 0

    for line in lines:
        p_cnt = 0
        o_cnt = 0
        s_cnt = 0
        e_cnt = 0
        for idx in line:
            v = board[idx]
            if v == perspective:
                p_cnt += 1
            elif v == opp:
                o_cnt += 1
            elif v == SQUARE:
                s_cnt += 1
            else:
                e_cnt += 1

        if not is_wild:
            # Wall / classic / line_clear: squares block lines
            if s_cnt == 0:
                if o_cnt == 0 and p_cnt > 0:
                    score += weights[p_cnt]
                    if p_cnt == k - 1 and e_cnt == 1:
                        if mover == perspective:
                            mover_immediate_win = True
                        else:
                            other_immediate_threats += 1
                elif p_cnt == 0 and o_cnt > 0:
                    score -= weights[o_cnt]
                    if o_cnt == k - 1 and e_cnt == 1:
                        if mover == opp:
                            mover_immediate_win = True
                        else:
                            other_immediate_threats += 1
        else:
            # Wildcard variants
            if role == "wildcard_single":
                p_eff = p_cnt + min(s_cnt, 1)
                o_eff = o_cnt + min(s_cnt, 1)
                if o_cnt == 0 and s_cnt <= 1 and p_eff > 0:
                    score += weights[min(p_eff, k - 1)]
                    if p_eff == k - 1 and e_cnt == 1:
                        if mover == perspective:
                            mover_immediate_win = True
                        else:
                            other_immediate_threats += 1
                if p_cnt == 0 and s_cnt <= 1 and o_eff > 0:
                    score -= weights[min(o_eff, k - 1)]
                    if o_eff == k - 1 and e_cnt == 1:
                        if mover == opp:
                            mover_immediate_win = True
                        else:
                            other_immediate_threats += 1
            else:
                if o_cnt == 0 and (p_cnt > 0 or (role == "wildcard_pure_win" and s_cnt > 0)):
                    eff = min(p_cnt + s_cnt, k - 1)
                    mult = 0.85 if p_cnt == 0 else 1.0
                    score += mult * weights[eff]
                    if eff == k - 1 and e_cnt == 1 and (p_cnt > 0 or role == "wildcard_pure_win"):
                        if mover == perspective:
                            mover_immediate_win = True
                        else:
                            other_immediate_threats += 1
                if p_cnt == 0 and (o_cnt > 0 or (role == "wildcard_pure_win" and s_cnt > 0)):
                    eff = min(o_cnt + s_cnt, k - 1)
                    mult = 0.85 if o_cnt == 0 else 1.0
                    score -= mult * weights[eff]
                    if eff == k - 1 and e_cnt == 1 and (o_cnt > 0 or role == "wildcard_pure_win"):
                        if mover == opp:
                            mover_immediate_win = True
                        else:
                            other_immediate_threats += 1

    if mover_immediate_win and not rules.is_stochastic:
        # Active mover can win right now with their own mark!
        return 0.92 if mover == perspective else -0.92

    if other_immediate_threats >= 2:
        # Fork threat for the non-mover
        score += 18.0 if mover == opp else -18.0

    # Center control bonus
    center = (n - 1) / 2.0
    for idx, v in enumerate(board):
        if v == perspective or v == opp:
            r, c = divmod(idx, n)
            dist = abs(r - center) + abs(c - center)
            bonus = max(0.0, (n - dist) * 0.18)
            score += bonus if v == perspective else -bonus

    # Square pool resource value (for personal pools)
    if rules.square_mode == "personal_pool":
        p_left = state.squares_x_left if perspective == PLAYER_X else state.squares_o_left
        o_left = state.squares_o_left if perspective == PLAYER_X else state.squares_x_left
        score += (p_left - o_left) * 1.4

    # Small tempo bonus for active player
    score += 0.6 if state.current_player == perspective else -0.6

    # Smooth squash into (-0.95, 0.95)
    return 0.95 * math.tanh(score / (10.0 * k))


class RandomAgent:
    def __init__(self) -> None:
        self.name = "Random"

    def select_move(self, state: GameState, rng: random.Random) -> Move:
        moves = legal_moves(state)
        return rng.choice(moves)


class TacticalAgent:
    """Shallow 1-ply tactical agent: wins immediately, blocks immediate losses, else heuristic."""

    def __init__(self, noise: float = 0.04) -> None:
        self.name = "Tactical"
        self.noise = noise

    def select_move(self, state: GameState, rng: random.Random) -> Move:
        moves = legal_moves(state)
        if len(moves) == 1:
            return moves[0]

        me = state.current_player
        best_val = -2.0
        best_moves: list[Move] = []

        for mv in moves:
            nxt = apply_move(state, mv, rng=None)
            if nxt.winner == me:
                return mv
            if nxt.winner == -me:
                val = -1.0
            elif nxt.winner == 0:
                val = 0.0
            else:
                # Check if opponent has an immediate winning reply
                opp_can_win = False
                for opp_mv in legal_moves(nxt):
                    after_opp = apply_move(nxt, opp_mv, rng=None)
                    if after_opp.winner == -me:
                        opp_can_win = True
                        break
                if opp_can_win:
                    val = -0.88
                else:
                    val = evaluate_state(nxt, me)

            val += rng.uniform(-self.noise, self.noise)
            if val > best_val:
                best_val = val
                best_moves = [mv]
            elif abs(val - best_val) < 1e-9:
                best_moves.append(mv)

        return rng.choice(best_moves)


def _order_moves(state: GameState, moves: list[Move]) -> list[Move]:
    """Cheap center-first + own-move-first ordering for alpha-beta pruning."""
    n = state.rules.board_size
    center = (n - 1) / 2.0

    def key(mv: Move) -> float:
        kind, idx = mv
        r, c = divmod(idx, n)
        dist = abs(r - center) + abs(c - center)
        # Check occupied overwrite slightly higher priority than corner empty
        occ_bonus = -0.4 if (kind == MOVE_SQUARE and state.board[idx] == -state.current_player) else 0.0
        return dist + occ_bonus + (0.15 if kind == MOVE_SQUARE else 0.0)

    return sorted(moves, key=key)


class AlphaBetaAgent:
    """Depth-limited Negamax with Alpha-Beta, transposition table, and Expectiminimax for chance nodes."""

    def __init__(self, depth: int = 3, top_k_noise: float = 0.0, opening_random_plies: int = 0) -> None:
        self.depth = depth
        self.top_k_noise = top_k_noise
        self.opening_random_plies = opening_random_plies
        self.name = f"AlphaBeta(d={depth})"

    def select_move(self, state: GameState, rng: random.Random) -> Move:
        moves = legal_moves(state)
        if len(moves) == 1:
            return moves[0]

        if state.plies < self.opening_random_plies:
            # Sample among non-blundering moves for opening variety in tournaments
            scored = self._score_root_moves(state, moves, max(1, self.depth - 1))
            best_s = max(s for _, s in scored)
            good = [m for m, s in scored if s >= best_s - 0.12]
            return rng.choice(good)

        scored = self._score_root_moves(state, moves, self.depth)
        if self.top_k_noise > 0.0:
            scored = [(m, s + rng.uniform(-self.top_k_noise, self.top_k_noise)) for m, s in scored]
        best_s = max(s for _, s in scored)
        best_moves = [m for m, s in scored if s >= best_s - 1e-6]
        return rng.choice(best_moves)

    def evaluate_root(self, state: GameState, depth: int | None = None) -> float:
        """Return search evaluation from current_player's perspective in [-1, 1]."""
        if state.is_terminal:
            return evaluate_state(state, state.current_player)
        d = self.depth if depth is None else depth
        tt: dict[tuple, tuple[int, float]] = {}
        return self._search(state, d, -2.0, 2.0, tt)

    def _score_root_moves(self, state: GameState, moves: list[Move], depth: int) -> list[tuple[Move, float]]:
        tt: dict[tuple, tuple[int, float]] = {}
        me = state.current_player
        ordered = _order_moves(state, moves)
        results: list[tuple[Move, float]] = []
        for mv in ordered:
            nxt = apply_move(state, mv, rng=None)
            if nxt.winner == me:
                # Prefer faster wins slightly
                results.append((mv, 1.0 - 0.001 * nxt.plies))
                continue
            if nxt.winner == -me:
                results.append((mv, -1.0 + 0.001 * nxt.plies))
                continue
            if nxt.winner == 0:
                results.append((mv, 0.0))
                continue

            if state.rules.is_stochastic:
                val = -self._chance_node(nxt, depth - 1, tt)
            else:
                val = -self._search(nxt, depth - 1, -2.0, 2.0, tt)
            results.append((mv, val))
        return results

    def _chance_node(self, state: GameState, depth: int, tt: dict[tuple, tuple[int, float]]) -> float:
        """Expected value from `state.current_player`'s perspective before die/coin roll."""
        if state.is_terminal:
            return evaluate_state(state, state.current_player)
        if depth <= 0:
            return evaluate_state(state, state.current_player)

        p = state.rules.forced_prob
        # Branch 1: forced own piece
        st_own = state.clone()
        st_own.forced_piece = MOVE_OWN
        v_own = self._search(st_own, depth, -2.0, 2.0, tt)

        # Branch 2: forced square
        st_sq = state.clone()
        st_sq.forced_piece = MOVE_SQUARE
        if not legal_moves(st_sq):
            return v_own
        v_sq = self._search(st_sq, depth, -2.0, 2.0, tt)
        return (1.0 - p) * v_own + p * v_sq

    def _search(
        self,
        state: GameState,
        depth: int,
        alpha: float,
        beta: float,
        tt: dict[tuple, tuple[int, float]],
    ) -> float:
        me = state.current_player
        if state.winner is not None:
            if state.winner == 0:
                return 0.0
            return (1.0 - 0.001 * state.plies) if state.winner == me else (-1.0 + 0.001 * state.plies)
        if depth <= 0:
            return evaluate_state(state, me)

        key = state.state_key()
        cached = tt.get(key)
        if cached is not None and cached[0] >= depth:
            return cached[1]

        moves = _order_moves(state, legal_moves(state))
        if not moves:
            return 0.0

        best = -2.0
        for mv in moves:
            nxt = apply_move(state, mv, rng=None)
            if nxt.is_terminal:
                if nxt.winner == 0:
                    val = 0.0
                elif nxt.winner == me:
                    val = 1.0 - 0.001 * nxt.plies
                else:
                    val = -1.0 + 0.001 * nxt.plies
            elif state.rules.is_stochastic:
                val = -self._chance_node(nxt, depth - 1, tt)
            else:
                val = -self._search(nxt, depth - 1, -beta, -alpha, tt)

            if val > best:
                best = val
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break

        # Store only exact/useful depth bounds (conservative: store when full window or non-cutoff)
        if best > -2.0 and alpha < beta:
            tt[key] = (depth, best)
        return best


class _MCTSNode:
    __slots__ = ("move", "parent", "player_just_moved", "children", "untried_moves", "visits", "value_sum")

    def __init__(
        self,
        move: Move | None,
        parent: _MCTSNode | None,
        player_just_moved: int,
        untried_moves: list[Move],
    ) -> None:
        self.move = move
        self.parent = parent
        self.player_just_moved = player_just_moved
        self.children: list[_MCTSNode] = []
        self.untried_moves = untried_moves
        self.visits = 0
        self.value_sum = 0.0

    def uct_select_child(self, c_explore: float) -> _MCTSNode:
        log_parent = math.log(self.visits)
        best_score = -1e9
        best_child = self.children[0]
        for child in self.children:
            exploit = child.value_sum / child.visits
            explore = c_explore * math.sqrt(log_parent / child.visits)
            score = exploit + explore
            if score > best_score:
                best_score = score
                best_child = child
        return best_child


class MCTSAgent:
    """Monte Carlo Tree Search (UCT) with fast tactical rollouts (handles stochastic games too)."""

    def __init__(
        self,
        iterations: int = 250,
        c_explore: float = 1.35,
        tactical_rollout: bool = True,
    ) -> None:
        self.iterations = iterations
        self.c_explore = c_explore
        self.tactical_rollout = tactical_rollout
        self.name = f"MCTS({iterations})"

    def select_move(self, state: GameState, rng: random.Random) -> Move:
        moves = legal_moves(state)
        if len(moves) == 1:
            return moves[0]

        # Instant win check + prune 1-ply losing blunders at root
        me = state.current_player
        safe_moves: list[Move] = []
        for mv in moves:
            nxt = apply_move(state, mv, rng=None)
            if nxt.winner == me:
                return mv
            if nxt.winner == -me:
                continue
            if not state.rules.is_stochastic and not nxt.is_terminal:
                opp_wins_next = False
                for opp_mv in legal_moves(nxt):
                    if apply_move(nxt, opp_mv, rng=None).winner == -me:
                        opp_wins_next = True
                        break
                if not opp_wins_next:
                    safe_moves.append(mv)
            else:
                safe_moves.append(mv)

        root_moves = safe_moves if safe_moves else moves
        if len(root_moves) == 1:
            return root_moves[0]

        root = _MCTSNode(
            move=None,
            parent=None,
            player_just_moved=-state.current_player,
            untried_moves=root_moves.copy(),
        )

        for _ in range(self.iterations):
            node = root
            sim = state.clone()

            # 1. Selection
            while not sim.is_terminal and not node.untried_moves and node.children:
                if sim.rules.is_stochastic:
                    # Only pick children legal under current sampled chance outcome
                    cur_legal = set(legal_moves(sim))
                    valid_children = [ch for ch in node.children if ch.move in cur_legal]
                    if not valid_children:
                        break
                    log_n = math.log(max(1, node.visits))
                    node = max(
                        valid_children,
                        key=lambda ch: (ch.value_sum / ch.visits) + self.c_explore * math.sqrt(log_n / ch.visits),
                    )
                else:
                    node = node.uct_select_child(self.c_explore)
                sim = apply_move(sim, node.move, rng=rng, inplace=True)

            # 2. Expansion
            if not sim.is_terminal and node.untried_moves:
                if sim.rules.is_stochastic:
                    cur_legal = set(legal_moves(sim))
                    candidates = [m for m in node.untried_moves if m in cur_legal]
                    mv = rng.choice(candidates) if candidates else rng.choice(list(cur_legal))
                    if mv in node.untried_moves:
                        node.untried_moves.remove(mv)
                else:
                    idx = rng.randrange(len(node.untried_moves))
                    mv = node.untried_moves.pop(idx)
                mover = sim.current_player
                sim = apply_move(sim, mv, rng=rng, inplace=True)
                child_untried = legal_moves(sim) if not sim.is_terminal else []
                child = _MCTSNode(
                    move=mv,
                    parent=node,
                    player_just_moved=mover,
                    untried_moves=child_untried,
                )
                node.children.append(child)
                node = child

            # 3. Rollout
            winner = self._rollout(sim, rng)

            # 4. Backpropagation
            while node is not None:
                node.visits += 1
                if winner == 0:
                    node.value_sum += 0.5
                elif winner == node.player_just_moved:
                    node.value_sum += 1.0
                node = node.parent

        if not root.children:
            return rng.choice(moves)
        best_child = max(root.children, key=lambda ch: ch.visits)
        return best_child.move  # type: ignore[return-value]

    def _rollout(self, state: GameState, rng: random.Random) -> int:
        while not state.is_terminal:
            moves = legal_moves(state)
            if not moves:
                return 0
            chosen: Move | None = None
            if self.tactical_rollout and len(moves) <= 26:
                me = state.current_player
                # 1. Fast scan for immediate win
                for mv in moves:
                    nxt = apply_move(state, mv, rng=None)
                    if nxt.winner == me:
                        return me
                # 2. Fast tactical block: if opponent would win on an empty cell, grab/seal it
                opp_win_cells: list[int] = []
                board = state.board
                opp = -me
                for idx, v in enumerate(board):
                    if v == EMPTY:
                        board[idx] = opp
                        from tic_tac_square.engine import check_winner_after_move
                        w, _ = check_winner_after_move(board, state.rules, idx, opp, MOVE_OWN)
                        board[idx] = EMPTY
                        if w == opp:
                            opp_win_cells.append(idx)
                if opp_win_cells:
                    target = opp_win_cells[0]
                    if (MOVE_OWN, target) in moves:
                        chosen = (MOVE_OWN, target)
                    elif (MOVE_SQUARE, target) in moves:
                        chosen = (MOVE_SQUARE, target)
            if chosen is None:
                chosen = rng.choice(moves)
            state = apply_move(state, chosen, rng=rng, inplace=True)
        return state.winner if state.winner is not None else 0
