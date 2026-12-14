/**
 * Client-side AI for Tic-Tac-Square:
 * - Easy: Tactical 1-ply with human-like noise
 * - Medium: Alpha-Beta / Expectiminimax depth 2
 * - Hard: Alpha-Beta / Expectiminimax depth 3-4 with transposition table & threat detection
 */

import {
  EMPTY,
  MOVE_OWN,
  MOVE_SQUARE,
  PLAYER_O,
  PLAYER_X,
  SQUARE,
  applyMove,
  cloneState,
  getWinningLines,
  isStochastic,
  legalMoves,
  stateKey,
} from "./engine.js";

export function evaluateState(state, perspective) {
  if (state.winner !== null) {
    if (state.winner === 0) return 0;
    return state.winner === perspective ? 1 : -1;
  }

  const rules = state.rules;
  const board = state.board;
  const n = rules.board_size;
  const k = rules.win_length;
  const role = rules.square_role;
  const lines = getWinningLines(n, k);
  const opp = -perspective;
  const mover = state.currentPlayer;

  const weights = [0];
  for (let i = 1; i < k; i++) weights.push(Math.pow(4.5, i - 1));

  const isWild =
    role === "wildcard" ||
    role === "wildcard_pure_win" ||
    role === "wildcard_single" ||
    role === "misere_square";

  let score = 0;
  let moverImmediateWin = false;
  let otherThreats = 0;

  for (const line of lines) {
    let pCnt = 0;
    let oCnt = 0;
    let sCnt = 0;
    let eCnt = 0;
    for (const idx of line) {
      const v = board[idx];
      if (v === perspective) pCnt++;
      else if (v === opp) oCnt++;
      else if (v === SQUARE) sCnt++;
      else eCnt++;
    }

    if (!isWild) {
      if (sCnt === 0) {
        if (oCnt === 0 && pCnt > 0) {
          score += weights[pCnt];
          if (pCnt === k - 1 && eCnt === 1) {
            if (mover === perspective) moverImmediateWin = true;
            else otherThreats++;
          }
        } else if (pCnt === 0 && oCnt > 0) {
          score -= weights[oCnt];
          if (oCnt === k - 1 && eCnt === 1) {
            if (mover === opp) moverImmediateWin = true;
            else otherThreats++;
          }
        }
      }
    } else if (role === "wildcard_single") {
      const pEff = pCnt + Math.min(sCnt, 1);
      const oEff = oCnt + Math.min(sCnt, 1);
      if (oCnt === 0 && sCnt <= 1 && pEff > 0) {
        score += weights[Math.min(pEff, k - 1)];
        if (pEff === k - 1 && eCnt === 1) {
          if (mover === perspective) moverImmediateWin = true;
          else otherThreats++;
        }
      }
      if (pCnt === 0 && sCnt <= 1 && oEff > 0) {
        score -= weights[Math.min(oEff, k - 1)];
        if (oEff === k - 1 && eCnt === 1) {
          if (mover === opp) moverImmediateWin = true;
          else otherThreats++;
        }
      }
    } else {
      if (oCnt === 0 && (pCnt > 0 || (role === "wildcard_pure_win" && sCnt > 0))) {
        const eff = Math.min(pCnt + sCnt, k - 1);
        score += (pCnt === 0 ? 0.85 : 1.0) * weights[eff];
        if (eff === k - 1 && eCnt === 1) {
          if (mover === perspective) moverImmediateWin = true;
          else otherThreats++;
        }
      }
      if (pCnt === 0 && (oCnt > 0 || (role === "wildcard_pure_win" && sCnt > 0))) {
        const eff = Math.min(oCnt + sCnt, k - 1);
        score -= (oCnt === 0 ? 0.85 : 1.0) * weights[eff];
        if (eff === k - 1 && eCnt === 1) {
          if (mover === opp) moverImmediateWin = true;
          else otherThreats++;
        }
      }
    }
  }

  if (moverImmediateWin && !isStochastic(rules)) {
    return mover === perspective ? 0.92 : -0.92;
  }
  if (otherThreats >= 2) {
    score += mover === opp ? 18 : -18;
  }

  // Center control
  const center = (n - 1) / 2;
  for (let i = 0; i < board.length; i++) {
    const v = board[i];
    if (v === perspective || v === opp) {
      const r = Math.floor(i / n);
      const c = i % n;
      const dist = Math.abs(r - center) + Math.abs(c - center);
      const bonus = Math.max(0, (n - dist) * 0.18);
      score += v === perspective ? bonus : -bonus;
    }
  }

  // Personal square resource value
  if (rules.square_mode === "personal_pool") {
    const pLeft = perspective === PLAYER_X ? state.squaresXLeft : state.squaresOLeft;
    const oLeft = perspective === PLAYER_X ? state.squaresOLeft : state.squaresXLeft;
    score += (pLeft - oLeft) * 1.4;
  }

  score += mover === perspective ? 0.6 : -0.6;
  return 0.95 * Math.tanh(score / (10 * k));
}

function orderMoves(state, moves) {
  const n = state.rules.board_size;
  const center = (n - 1) / 2;
  const opp = -state.currentPlayer;
  return moves.slice().sort((a, b) => {
    const ra = Math.floor(a[1] / n), ca = a[1] % n;
    const rb = Math.floor(b[1] / n), cb = b[1] % n;
    const da = Math.abs(ra - center) + Math.abs(ca - center) + (a[0] === MOVE_SQUARE && state.board[a[1]] === opp ? -0.4 : 0) + (a[0] === MOVE_SQUARE ? 0.15 : 0);
    const db = Math.abs(rb - center) + Math.abs(cb - center) + (b[0] === MOVE_SQUARE && state.board[b[1]] === opp ? -0.4 : 0) + (b[0] === MOVE_SQUARE ? 0.15 : 0);
    return da - db;
  });
}

function chanceNode(state, depth, tt, budget) {
  if (state.winner !== null || depth <= 0 || budget.nodes > budget.limit) {
    return evaluateState(state, state.currentPlayer);
  }
  const p = state.rules.forced_prob;
  const stOwn = cloneState(state);
  stOwn.forcedPiece = MOVE_OWN;
  const vOwn = search(stOwn, depth, -2, 2, tt, budget);

  const stSq = cloneState(state);
  stSq.forcedPiece = MOVE_SQUARE;
  if (legalMoves(stSq).length === 0) return vOwn;
  const vSq = search(stSq, depth, -2, 2, tt, budget);
  return (1 - p) * vOwn + p * vSq;
}

function search(state, depth, alpha, beta, tt, budget) {
  const me = state.currentPlayer;
  if (state.winner !== null) {
    if (state.winner === 0) return 0;
    return state.winner === me ? 1 - 0.001 * state.plies : -1 + 0.001 * state.plies;
  }
  if (depth <= 0 || budget.nodes > budget.limit) {
    return evaluateState(state, me);
  }
  budget.nodes++;

  const key = stateKey(state);
  const cached = tt.get(key);
  if (cached && cached.depth >= depth) return cached.val;

  const moves = orderMoves(state, legalMoves(state));
  if (moves.length === 0) return 0;

  let best = -2;
  const stoch = isStochastic(state.rules);
  for (const mv of moves) {
    const nxt = applyMove(state, mv, false);
    let val;
    if (nxt.winner !== null) {
      if (nxt.winner === 0) val = 0;
      else if (nxt.winner === me) val = 1 - 0.001 * nxt.plies;
      else val = -1 + 0.001 * nxt.plies;
    } else if (stoch) {
      val = -chanceNode(nxt, depth - 1, tt, budget);
    } else {
      val = -search(nxt, depth - 1, -beta, -alpha, tt, budget);
    }
    if (val > best) best = val;
    if (best > alpha) alpha = best;
    if (alpha >= beta) break;
  }

  if (alpha < beta) {
    tt.set(key, { depth, val: best });
  }
  return best;
}

export function chooseAIMove(state, difficulty = "hard") {
  const moves = legalMoves(state);
  if (moves.length === 0) return null;
  if (moves.length === 1) return { move: moves[0], score: evaluateState(state, state.currentPlayer) };

  const me = state.currentPlayer;
  const n = state.rules.board_size;

  if (difficulty === "easy") {
    // Tactical 1-ply with noticeable noise so beginners can beat it
    let bestVal = -99;
    let bestMoves = [];
    for (const mv of moves) {
      const nxt = applyMove(state, mv, false);
      if (nxt.winner === me) return { move: mv, score: 1 };
      let v = nxt.winner === -me ? -1 : nxt.winner === 0 ? 0 : evaluateState(nxt, me);
      v += (Math.random() - 0.5) * 0.45;
      if (v > bestVal) {
        bestVal = v;
        bestMoves = [mv];
      } else if (Math.abs(v - bestVal) < 1e-6) {
        bestMoves.push(mv);
      }
    }
    return { move: bestMoves[Math.floor(Math.random() * bestMoves.length)], score: bestVal };
  }

  let depth =
    difficulty === "medium"
      ? 2
      : n === 3
        ? 5
        : state.rules.gravity
          ? n === 4
            ? 5
            : 4
          : n === 4
            ? 3
            : 2;
  const nodeLimit = difficulty === "medium" ? 8000 : 42000;
  const tt = new Map();
  const budget = { nodes: 0, limit: nodeLimit };
  const ordered = orderMoves(state, moves);
  const stoch = isStochastic(state.rules);

  const scored = [];
  for (const mv of ordered) {
    const nxt = applyMove(state, mv, false);
    if (nxt.winner === me) {
      return { move: mv, score: 1 };
    }
    let val;
    if (nxt.winner === -me) val = -1 + 0.001 * nxt.plies;
    else if (nxt.winner === 0) val = 0;
    else if (stoch) val = -chanceNode(nxt, depth - 1, tt, budget);
    else val = -search(nxt, depth - 1, -2, 2, tt, budget);

    if (difficulty === "medium") val += (Math.random() - 0.5) * 0.06;
    scored.push({ move: mv, score: val });
  }

  let maxScore = -99;
  for (const s of scored) if (s.score > maxScore) maxScore = s.score;
  const top = scored.filter((s) => s.score >= maxScore - 0.008);
  return top[Math.floor(Math.random() * top.length)];
}

export function evaluatePositionForX(state) {
  if (state.winner !== null) return state.winner;
  const raw = evaluateState(state, PLAYER_X);
  return Math.max(-1, Math.min(1, raw));
}
