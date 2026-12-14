"""Self-Play Reinforcement Learning (Neural Value Network in NumPy) for Tic-Tac-Square.

Uses a 2-layer MLP value function trained via self-play TD(lambda) with Adam
and D4 dihedral symmetry augmentation to test whether non-trivial strategies
emerge and are learnable from scratch.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import random

import numpy as np

from tic_tac_square.agents import RandomAgent, TacticalAgent
from tic_tac_square.engine import (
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
    new_game,
)
from tic_tac_square.rules import GameRules
from tic_tac_square.solver import _d4_permutations


def encode_state(state: GameState, perspective: int, board_override: list[int] | None = None) -> np.ndarray:
    """Encode a GameState from `perspective`'s point of view into a flat float32 feature vector."""
    rules = state.rules
    n = rules.board_size
    n2 = n * n
    board = state.board if board_override is None else board_override
    opp = -perspective

    # 3 spatial planes: own, opp, square
    feats = np.zeros(3 * n2 + 10, dtype=np.float32)
    for i, v in enumerate(board):
        if v == perspective:
            feats[i] = 1.0
        elif v == opp:
            feats[n2 + i] = 1.0
        elif v == SQUARE:
            feats[2 * n2 + i] = 1.0

    # Global game context
    offset = 3 * n2
    if rules.square_mode == "personal_pool":
        p_sq = state.squares_x_left if perspective == PLAYER_X else state.squares_o_left
        o_sq = state.squares_o_left if perspective == PLAYER_X else state.squares_x_left
        cap = max(1, rules.squares_x, rules.squares_o)
        feats[offset] = p_sq / cap
        feats[offset + 1] = o_sq / cap
    elif rules.square_mode == "shared_pool":
        cap = max(1, rules.shared_squares)
        feats[offset + 2] = state.shared_squares_left / cap

    feats[offset + 3] = 1.0 if state.last_move_was_square else 0.0
    feats[offset + 4] = 1.0 if state.current_player == perspective else -1.0
    feats[offset + 5] = min(1.0, state.plies / max(1.0, float(n2)))

    # Tactical line-threat summary features (own 1-away, opp 1-away, own 2-away, opp 2-away)
    lines = get_winning_lines(n, rules.win_length)
    k = rules.win_length
    role = rules.square_role
    is_wild = role in ("wildcard", "wildcard_pure_win", "wildcard_single", "misere_square")
    own_1away = 0
    opp_1away = 0
    own_2away = 0
    opp_2away = 0
    for line in lines:
        p_cnt = 0
        o_cnt = 0
        s_cnt = 0
        for idx in line:
            v = board[idx]
            if v == perspective:
                p_cnt += 1
            elif v == opp:
                o_cnt += 1
            elif v == SQUARE:
                s_cnt += 1
        if not is_wild:
            if s_cnt == 0:
                if o_cnt == 0:
                    if p_cnt == k - 1:
                        own_1away += 1
                    elif p_cnt == k - 2:
                        own_2away += 1
                elif p_cnt == 0:
                    if o_cnt == k - 1:
                        opp_1away += 1
                    elif o_cnt == k - 2:
                        opp_2away += 1
        else:
            max_sq = 1 if role == "wildcard_single" else k
            if o_cnt == 0 and s_cnt <= max_sq and (p_cnt > 0 or role == "wildcard_pure_win"):
                eff = p_cnt + s_cnt
                if eff == k - 1:
                    own_1away += 1
                elif eff == k - 2:
                    own_2away += 1
            if p_cnt == 0 and s_cnt <= max_sq and (o_cnt > 0 or role == "wildcard_pure_win"):
                eff = o_cnt + s_cnt
                if eff == k - 1:
                    opp_1away += 1
                elif eff == k - 2:
                    opp_2away += 1

    feats[offset + 6] = min(1.0, own_1away / 3.0)
    feats[offset + 7] = min(1.0, opp_1away / 3.0)
    feats[offset + 8] = min(1.0, own_2away / 5.0)
    feats[offset + 9] = min(1.0, opp_2away / 5.0)
    return feats


class NeuralValueNet:
    """Compact NumPy 2-layer MLP value network with Adam optimizer."""

    def __init__(self, input_dim: int, h1: int = 64, h2: int = 32, lr: float = 0.003, seed: int = 0) -> None:
        rng = np.random.default_rng(seed)
        self.W1 = (rng.standard_normal((input_dim, h1)) * math.sqrt(2.0 / input_dim)).astype(np.float32)
        self.b1 = np.zeros(h1, dtype=np.float32)
        self.W2 = (rng.standard_normal((h1, h2)) * math.sqrt(2.0 / h1)).astype(np.float32)
        self.b2 = np.zeros(h2, dtype=np.float32)
        self.W3 = (rng.standard_normal((h2, 1)) * math.sqrt(1.0 / h2)).astype(np.float32)
        self.b3 = np.zeros(1, dtype=np.float32)

        self.lr = lr
        self.t = 0
        self.params = [self.W1, self.b1, self.W2, self.b2, self.W3, self.b3]
        self.m = [np.zeros_like(p) for p in self.params]
        self.v = [np.zeros_like(p) for p in self.params]

    def predict(self, x: np.ndarray) -> np.ndarray:
        """Forward pass on shape (B, D) or (D,) returning values in (-1, 1)."""
        single = x.ndim == 1
        inp = x[None, :] if single else x
        a1 = np.tanh(inp @ self.W1 + self.b1)
        a2 = np.tanh(a1 @ self.W2 + self.b2)
        out = np.tanh(a2 @ self.W3 + self.b3).squeeze(-1)
        return float(out[0]) if single else out

    def train_batch(self, x: np.ndarray, targets: np.ndarray, l2: float = 1e-4) -> float:
        """One Adam MSE step on batch (B, D) -> targets (B,)."""
        B = x.shape[0]
        z1 = x @ self.W1 + self.b1
        a1 = np.tanh(z1)
        z2 = a1 @ self.W2 + self.b2
        a2 = np.tanh(z2)
        z3 = a2 @ self.W3 + self.b3
        pred = np.tanh(z3)  # (B, 1)

        diff = pred - targets[:, None]
        loss = float(np.mean(diff * diff))

        # Backprop through MSE + tanh
        d_z3 = (2.0 / B) * diff * (1.0 - pred * pred)
        gW3 = a2.T @ d_z3 + l2 * self.W3
        gb3 = np.sum(d_z3, axis=0)

        d_a2 = d_z3 @ self.W3.T
        d_z2 = d_a2 * (1.0 - a2 * a2)
        gW2 = a1.T @ d_z2 + l2 * self.W2
        gb2 = np.sum(d_z2, axis=0)

        d_a1 = d_z2 @ self.W2.T
        d_z1 = d_a1 * (1.0 - a1 * a1)
        gW1 = x.T @ d_z1 + l2 * self.W1
        gb1 = np.sum(d_z1, axis=0)

        grads = [gW1, gb1, gW2, gb2, gW3, gb3]
        self.t += 1
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        lr_t = self.lr * math.sqrt(1.0 - beta2 ** self.t) / (1.0 - beta1 ** self.t)
        for idx, (p, g) in enumerate(zip(self.params, grads)):
            self.m[idx] = beta1 * self.m[idx] + (1.0 - beta1) * g
            self.v[idx] = beta2 * self.v[idx] + (1.0 - beta2) * (g * g)
            p -= lr_t * self.m[idx] / (np.sqrt(self.v[idx]) + eps)

        return loss


class RLValueAgent:
    """Agent selecting moves via 1-ply lookahead (with tactical safety check) using a NeuralValueNet."""

    def __init__(self, net: NeuralValueNet, epsilon: float = 0.0, temperature: float = 0.0) -> None:
        self.net = net
        self.epsilon = epsilon
        self.temperature = temperature
        self.name = "RL-ValueNet"

    def select_move(self, state: GameState, rng: random.Random) -> Move:
        moves = legal_moves(state)
        if len(moves) == 1:
            return moves[0]
        if self.epsilon > 0.0 and rng.random() < self.epsilon:
            return rng.choice(moves)

        me = state.current_player
        next_states: list[tuple[Move, GameState]] = []
        non_terminal_feats: list[np.ndarray] = []
        non_terminal_indices: list[int] = []
        scores = np.zeros(len(moves), dtype=np.float32)

        for idx, mv in enumerate(moves):
            nxt = apply_move(state, mv, rng=None)
            next_states.append((mv, nxt))
            if nxt.winner == me:
                return mv
            if nxt.winner == -me:
                scores[idx] = -1.0
            elif nxt.winner == 0:
                scores[idx] = 0.0
            else:
                non_terminal_indices.append(idx)
                non_terminal_feats.append(encode_state(nxt, me))

        if non_terminal_feats:
            preds = self.net.predict(np.stack(non_terminal_feats, axis=0))
            for idx, val in zip(non_terminal_indices, preds):
                scores[idx] = float(val)

        if self.temperature > 1e-6:
            scaled = (scores - np.max(scores)) / self.temperature
            probs = np.exp(scaled)
            probs /= np.sum(probs)
            r = rng.random()
            cum = 0.0
            for mv, p in zip(moves, probs):
                cum += float(p)
                if r <= cum:
                    return mv
            return moves[-1]

        best_val = float(np.max(scores))
        best_moves = [moves[i] for i, s in enumerate(scores) if s >= best_val - 1e-6]
        return rng.choice(best_moves)


@dataclass
class RLTrainingSummary:
    variant_id: str
    episodes: int
    eval_checkpoints: list[dict]
    final_vs_random_score: float
    final_vs_tactical_score: float
    selfplay_x_win_rate: float
    selfplay_o_win_rate: float
    selfplay_draw_rate: float
    selfplay_avg_squares: float
    selfplay_avg_plies: float
    square_timing_early_mid_late: list[float]


def _eval_match(rules: GameRules, agent_a, agent_b, n_games: int, rng: random.Random) -> float:
    """Return average score of agent_a against agent_b (1=win, 0.5=draw, 0=loss), balanced X/O."""
    score = 0.0
    for g in range(n_games):
        a_is_x = (g % 2 == 0)
        st = new_game(rules, rng)
        while not st.is_terminal:
            actor = agent_a if ((st.current_player == PLAYER_X) == a_is_x) else agent_b
            mv = actor.select_move(st, rng)
            st = apply_move(st, mv, rng=rng, inplace=True)
        if st.winner == 0:
            score += 0.5
        elif (st.winner == PLAYER_X and a_is_x) or (st.winner == PLAYER_O and not a_is_x):
            score += 1.0
    return score / max(1, n_games)


def train_selfplay_rl(
    rules: GameRules,
    episodes: int = 450,
    seed: int = 42,
    eval_every: int = 150,
) -> tuple[RLValueAgent, RLTrainingSummary]:
    """Train a NeuralValueNet via TD(lambda) self-play and return agent + learning telemetry."""
    rng = random.Random(seed)
    n = rules.board_size
    input_dim = 3 * n * n + 10
    net = NeuralValueNet(input_dim=input_dim, h1=64, h2=32, lr=0.0035, seed=seed)
    perms = _d4_permutations(n)

    random_opp = RandomAgent()
    tactical_opp = TacticalAgent(noise=0.05)

    checkpoints: list[dict] = []
    replay_x: list[np.ndarray] = []
    replay_y: list[float] = []
    max_replay = 6000
    lam = 0.7

    for ep in range(1, episodes + 1):
        frac = ep / episodes
        eps = 0.28 * (1.0 - frac) + 0.04
        temp = 0.20 * (1.0 - frac) + 0.03
        player = RLValueAgent(net, epsilon=eps, temperature=temp)

        st = new_game(rules, rng)
        traj: list[tuple[GameState, int]] = []
        while not st.is_terminal:
            mv = player.select_move(st, rng)
            mover = st.current_player
            st = apply_move(st, mv, rng=rng)
            traj.append((st, mover))

        final_winner = st.winner if st.winner is not None else 0

        # Compute TD(lambda) targets backwards from terminal outcome
        # Value of state `s_t` from `mover_t`'s perspective
        next_val_x = float(final_winner)  # +1 X win, -1 O win, 0 draw
        for idx in range(len(traj) - 1, -1, -1):
            s_t, mover_t = traj[idx]
            outcome_for_mover = float(final_winner * mover_t)
            if idx == len(traj) - 1:
                target = outcome_for_mover
            else:
                v_boot = net.predict(encode_state(s_t, mover_t))
                target = (1.0 - lam) * v_boot + lam * (next_val_x * mover_t)
            next_val_x = target * mover_t

            # Add original + 1 valid symmetry per step for fast 2x augmentation
            replay_x.append(encode_state(s_t, mover_t))
            replay_y.append(float(target))
            if rules.gravity:
                sym_board = [s_t.board[r * n + (n - 1 - c)] for r in range(n) for c in range(n)]
            else:
                perm = perms[rng.randrange(len(perms))]
                sym_board = [s_t.board[p] for p in perm]
            replay_x.append(encode_state(s_t, mover_t, board_override=sym_board))
            replay_y.append(float(target))

        if len(replay_x) > max_replay:
            replay_x = replay_x[-max_replay:]
            replay_y = replay_y[-max_replay:]

        # Mini-batch gradient updates every 4 episodes
        if ep % 4 == 0 and len(replay_x) >= 64:
            for _ in range(3):
                idxs = [rng.randrange(len(replay_x)) for _ in range(64)]
                bx = np.stack([replay_x[i] for i in idxs], axis=0)
                by = np.array([replay_y[i] for i in idxs], dtype=np.float32)
                net.train_batch(bx, by)

        if ep % eval_every == 0 or ep == episodes:
            eval_agent = RLValueAgent(net, epsilon=0.0, temperature=0.0)
            vs_rand = _eval_match(rules, eval_agent, random_opp, 30, rng)
            vs_tact = _eval_match(rules, eval_agent, tactical_opp, 30, rng)
            checkpoints.append(
                {
                    "episode": ep,
                    "vs_random": round(vs_rand, 3),
                    "vs_tactical": round(vs_tact, 3),
                }
            )

    # Evaluate learned RL self-play dynamics (mild temperature for strategy diversity)
    sp_agent = RLValueAgent(net, epsilon=0.0, temperature=0.06)
    n_sp = 60
    x_wins = 0
    o_wins = 0
    draws = 0
    total_sq = 0
    total_plies = 0
    sq_buckets = [0, 0, 0]  # early, mid, late thirds of game

    for _ in range(n_sp):
        st = new_game(rules, rng)
        sq_plies: list[int] = []
        while not st.is_terminal:
            mv = sp_agent.select_move(st, rng)
            if mv[0] == MOVE_SQUARE:
                sq_plies.append(st.plies)
            st = apply_move(st, mv, rng=rng, inplace=True)
        if st.winner == PLAYER_X:
            x_wins += 1
        elif st.winner == PLAYER_O:
            o_wins += 1
        else:
            draws += 1
        total_sq += st.squares_played
        total_plies += st.plies
        denom = max(1, st.plies)
        for p in sq_plies:
            frac_p = p / denom
            if frac_p < 1.0 / 3.0:
                sq_buckets[0] += 1
            elif frac_p < 2.0 / 3.0:
                sq_buckets[1] += 1
            else:
                sq_buckets[2] += 1

    sq_sum = max(1, sum(sq_buckets))
    timing = [round(b / sq_sum, 3) for b in sq_buckets]

    best_agent = RLValueAgent(net, epsilon=0.0, temperature=0.0)
    summary = RLTrainingSummary(
        variant_id=rules.id,
        episodes=episodes,
        eval_checkpoints=checkpoints,
        final_vs_random_score=checkpoints[-1]["vs_random"],
        final_vs_tactical_score=checkpoints[-1]["vs_tactical"],
        selfplay_x_win_rate=round(x_wins / n_sp, 3),
        selfplay_o_win_rate=round(o_wins / n_sp, 3),
        selfplay_draw_rate=round(draws / n_sp, 3),
        selfplay_avg_squares=round(total_sq / n_sp, 2),
        selfplay_avg_plies=round(total_plies / n_sp, 2),
        square_timing_early_mid_late=timing,
    )
    return best_agent, summary
