/**
 * Tic-Tac-Square JavaScript Game Engine
 * Exact 1:1 mirror of src/tic_tac_square/engine.py (including gravity,
 * first_move_is_square, custom startingPlayer, boxedUnder, and winningLine).
 */

export const EMPTY = 0;
export const PLAYER_X = 1;
export const PLAYER_O = -1;
export const SQUARE = 2;

export const MOVE_OWN = 0;
export const MOVE_SQUARE = 1;

const linesCache = new Map();
const linesByCellCache = new Map();

export function getWinningLines(boardSize, winLength) {
  const key = `${boardSize}_${winLength}`;
  if (linesCache.has(key)) return linesCache.get(key);
  const n = boardSize;
  const k = winLength;
  const lines = [];
  const dirs = [
    [0, 1],
    [1, 0],
    [1, 1],
    [1, -1],
  ];
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      for (const [dr, dc] of dirs) {
        const er = r + (k - 1) * dr;
        const ec = c + (k - 1) * dc;
        if (er >= 0 && er < n && ec >= 0 && ec < n) {
          const line = [];
          for (let i = 0; i < k; i++) {
            line.push((r + i * dr) * n + (c + i * dc));
          }
          lines.push(line);
        }
      }
    }
  }
  linesCache.set(key, lines);
  return lines;
}

export function getLinesByCell(boardSize, winLength) {
  const key = `${boardSize}_${winLength}`;
  if (linesByCellCache.has(key)) return linesByCellCache.get(key);
  const lines = getWinningLines(boardSize, winLength);
  const byCell = Array.from({ length: boardSize * boardSize }, () => []);
  for (const line of lines) {
    for (const idx of line) byCell[idx].push(line);
  }
  linesByCellCache.set(key, byCell);
  return byCell;
}

export function isStochastic(rules) {
  return rules.square_mode === "die_forced" && rules.forced_prob > 0 && rules.forced_prob < 1;
}

export function newGame(rules, resolveRoll = true, startingPlayer = PLAYER_X) {
  const n = rules.board_size;
  const board = new Array(n * n).fill(EMPTY);
  const boxedUnder = new Array(n * n).fill(EMPTY);
  if (rules.center_starts_square && n % 2 === 1) {
    board[Math.floor((n * n) / 2)] = SQUARE;
  }
  const state = {
    rules,
    board,
    boxedUnder,
    currentPlayer: startingPlayer,
    startingPlayer,
    squaresXLeft: rules.squares_x || 0,
    squaresOLeft: rules.squares_o || 0,
    sharedSquaresLeft: rules.shared_squares || 0,
    lastMoveWasSquare: false,
    plies: 0,
    winner: null,
    winningLine: null,
    forcedPiece: null,
    lastRoll: null,
    squaresPlayed: 0,
    overwritesPlayed: 0,
    clearsTriggered: 0,
    lastMove: null,
    lastCleared: [],
  };
  if (resolveRoll && isStochastic(rules)) {
    resolveChance(state);
  }
  return state;
}

export function cloneState(s) {
  return {
    rules: s.rules,
    board: s.board.slice(),
    boxedUnder: s.boxedUnder.slice(),
    currentPlayer: s.currentPlayer,
    startingPlayer: s.startingPlayer,
    squaresXLeft: s.squaresXLeft,
    squaresOLeft: s.squaresOLeft,
    sharedSquaresLeft: s.sharedSquaresLeft,
    lastMoveWasSquare: s.lastMoveWasSquare,
    plies: s.plies,
    winner: s.winner,
    winningLine: s.winningLine ? s.winningLine.slice() : null,
    forcedPiece: s.forcedPiece,
    lastRoll: s.lastRoll,
    squaresPlayed: s.squaresPlayed,
    overwritesPlayed: s.overwritesPlayed,
    clearsTriggered: s.clearsTriggered,
    lastMove: s.lastMove ? [...s.lastMove] : null,
    lastCleared: s.lastCleared.slice(),
  };
}

export function stateKey(s) {
  const mode = s.rules.square_mode;
  let pool = "";
  if (mode === "personal_pool") pool = `${s.squaresXLeft},${s.squaresOLeft}`;
  else if (mode === "shared_pool") pool = `${s.sharedSquaresLeft}`;
  else if (mode === "cooldown") pool = s.lastMoveWasSquare ? "1" : "0";
  else if (mode === "cadence") pool = `${s.plies % s.rules.cadence_n}`;
  else if (mode === "die_forced") pool = `${s.forcedPiece}`;
  const plyPart = s.rules.square_role === "line_clear" ? `:${s.plies}` : "";
  return `${s.board.join("")}|${s.currentPlayer}|${pool}${plyPart}`;
}

export function gravityLandingCell(board, n, col) {
  for (let r = n - 1; r >= 0; r--) {
    const idx = r * n + col;
    if (board[idx] === EMPTY) return idx;
  }
  return -1;
}

export function emptyPlayableCells(state) {
  const board = state.board;
  if (!state.rules.gravity) {
    const out = [];
    for (let i = 0; i < board.length; i++) if (board[i] === EMPTY) out.push(i);
    return out;
  }
  const n = state.rules.board_size;
  const out = [];
  for (let c = 0; c < n; c++) {
    const idx = gravityLandingCell(board, n, c);
    if (idx !== -1) out.push(idx);
  }
  return out;
}

export function squareCandidateCells(state) {
  if (state.rules.first_move_is_square && state.plies === 0) {
    return emptyPlayableCells(state);
  }
  const placement = state.rules.square_placement;
  const board = state.board;
  const opp = -state.currentPlayer;

  if (placement === "empty_only") return emptyPlayableCells(state);

  if (placement === "overwrite_any") {
    if (state.rules.gravity) {
      const out = emptyPlayableCells(state);
      for (let i = 0; i < board.length; i++) {
        if (board[i] === PLAYER_X || board[i] === PLAYER_O) out.push(i);
      }
      return out;
    }
    const out = [];
    for (let i = 0; i < board.length; i++) if (board[i] !== SQUARE) out.push(i);
    return out;
  }

  if (placement === "overwrite_opponent") {
    if (state.rules.gravity) {
      const out = emptyPlayableCells(state);
      for (let i = 0; i < board.length; i++) if (board[i] === opp) out.push(i);
      return out;
    }
    const out = [];
    for (let i = 0; i < board.length; i++) if (board[i] === EMPTY || board[i] === opp) out.push(i);
    return out;
  }

  if (placement === "overwrite_piece_only") {
    const out = [];
    for (let i = 0; i < board.length; i++) if (board[i] === PLAYER_X || board[i] === PLAYER_O) out.push(i);
    return out;
  }

  if (placement === "overwrite_opponent_only") {
    const out = [];
    for (let i = 0; i < board.length; i++) if (board[i] === opp) out.push(i);
    return out;
  }

  return [];
}

export function canAttemptSquare(state) {
  const rules = state.rules;
  if (rules.first_move_is_square && state.plies === 0) return [true, true];
  if (rules.square_role === "none" || rules.square_mode === "none") return [false, false];
  if (rules.no_square_first_move && state.plies === 0) return [false, false];

  const mode = rules.square_mode;
  if (mode === "personal_pool") {
    const left = state.currentPlayer === PLAYER_X ? state.squaresXLeft : state.squaresOLeft;
    return [left > 0, false];
  }
  if (mode === "shared_pool") return [state.sharedSquaresLeft > 0, false];
  if (mode === "cooldown") return [!state.lastMoveWasSquare, false];
  if (mode === "cadence") {
    if ((state.plies + 1) % rules.cadence_n === 0) return [true, true];
    return [false, false];
  }
  if (mode === "die_forced") {
    if (state.forcedPiece === MOVE_SQUARE) return [true, true];
    if (state.forcedPiece === MOVE_OWN) return [false, false];
    return [true, false];
  }
  return [false, false];
}

export function resolveChance(state) {
  if (state.winner !== null || !isStochastic(state.rules)) {
    state.forcedPiece = null;
    state.lastRoll = null;
    return null;
  }
  if (state.rules.no_square_first_move && state.plies === 0) {
    state.forcedPiece = MOVE_OWN;
    state.lastRoll = null;
    return MOVE_OWN;
  }
  const p = state.rules.forced_prob;
  let trigger = false;
  if (Math.abs(p - 1 / 3) < 0.02) {
    const die = Math.floor(Math.random() * 6) + 1;
    state.lastRoll = { type: "die", value: die };
    trigger = die === 3 || die === 6;
  } else if (Math.abs(p - 0.5) < 0.02) {
    const coin = Math.random() < 0.5 ? "□" : "X/O";
    state.lastRoll = { type: "coin", value: coin };
    trigger = coin === "□";
  } else {
    const r = Math.random();
    state.lastRoll = { type: "prob", value: Math.round(r * 100) };
    trigger = r < p;
  }
  if (trigger && squareCandidateCells(state).length > 0) {
    state.forcedPiece = MOVE_SQUARE;
  } else {
    state.forcedPiece = MOVE_OWN;
  }
  return state.forcedPiece;
}

function lineMatchesPlayer(board, line, player, role) {
  if (role === "none" || role === "wall" || role === "line_clear") {
    for (const idx of line) if (board[idx] !== player) return false;
    return true;
  }
  if (role === "wildcard_single") {
    let sq = 0;
    for (const idx of line) {
      const v = board[idx];
      if (v === player) continue;
      if (v === SQUARE) {
        sq++;
        if (sq > 1) return false;
      } else {
        return false;
      }
    }
    return true;
  }
  let own = 0;
  for (const idx of line) {
    const v = board[idx];
    if (v === player) own++;
    else if (v !== SQUARE) return false;
  }
  return own >= 1;
}

function findPureSquareLines(board, lines) {
  const pure = [];
  for (const line of lines) {
    let ok = true;
    for (const idx of line) {
      if (board[idx] !== SQUARE) {
        ok = false;
        break;
      }
    }
    if (ok) pure.push(line);
  }
  return pure;
}

export function checkWinnerAfterMove(board, rules, cell, mover, kind) {
  const role = rules.square_role;
  const cellLines = getLinesByCell(rules.board_size, rules.win_length)[cell];

  if (role === "line_clear") {
    if (kind === MOVE_SQUARE) {
      const pureLines = findPureSquareLines(board, cellLines);
      if (pureLines.length > 0) {
        const cleared = Array.from(new Set(pureLines.flat())).sort((a, b) => a - b);
        return { winner: null, winningLine: null, cleared };
      }
    }
    for (const line of cellLines) {
      if (lineMatchesPlayer(board, line, mover, role)) {
        return { winner: mover, winningLine: line, cleared: [] };
      }
    }
    return { winner: null, winningLine: null, cleared: [] };
  }

  if (role === "misere_square" && kind === MOVE_SQUARE) {
    const pureLines = findPureSquareLines(board, cellLines);
    if (pureLines.length > 0) {
      return { winner: -mover, winningLine: pureLines[0], cleared: [] };
    }
  }

  if (role === "wildcard_pure_win" && kind === MOVE_SQUARE) {
    const pureLines = findPureSquareLines(board, cellLines);
    if (pureLines.length > 0) {
      return { winner: mover, winningLine: pureLines[0], cleared: [] };
    }
  }

  let moverWinLine = null;
  let oppWinLine = null;
  const opp = -mover;
  for (const line of cellLines) {
    if (!moverWinLine && lineMatchesPlayer(board, line, mover, role)) moverWinLine = line;
    if (kind === MOVE_SQUARE && !oppWinLine && lineMatchesPlayer(board, line, opp, role)) oppWinLine = line;
  }

  if (moverWinLine) return { winner: mover, winningLine: moverWinLine, cleared: [] };
  if (oppWinLine) return { winner: opp, winningLine: oppWinLine, cleared: [] };
  return { winner: null, winningLine: null, cleared: [] };
}

function squareMoveWouldWinForMover(state, cell) {
  const prev = state.board[cell];
  state.board[cell] = SQUARE;
  const res = checkWinnerAfterMove(state.board, state.rules, cell, state.currentPlayer, MOVE_SQUARE);
  state.board[cell] = prev;
  return res.winner === state.currentPlayer;
}

export function legalMoves(state) {
  if (state.winner !== null) return [];
  const rules = state.rules;
  const [canSq, mustSq] = canAttemptSquare(state);

  const sqMoves = [];
  if (canSq) {
    const candidates = squareCandidateCells(state);
    if (rules.no_win_on_square_turn) {
      for (const idx of candidates) {
        if (!squareMoveWouldWinForMover(state, idx)) sqMoves.push([MOVE_SQUARE, idx]);
      }
    } else {
      for (const idx of candidates) sqMoves.push([MOVE_SQUARE, idx]);
    }
  }

  if (mustSq && sqMoves.length > 0) return sqMoves;

  const moves = [];
  for (const idx of emptyPlayableCells(state)) moves.push([MOVE_OWN, idx]);
  for (const m of sqMoves) moves.push(m);
  return moves;
}

export function applyMove(state, move, resolveRoll = true) {
  const nxt = cloneState(state);
  const [kind, cell] = move;
  const rules = nxt.rules;
  const mover = nxt.currentPlayer;
  nxt.lastCleared = [];

  if (kind === MOVE_OWN) {
    nxt.board[cell] = mover;
    nxt.lastMoveWasSquare = false;
  } else {
    const isOpeningSeed = Boolean(rules.first_move_is_square) && nxt.plies === 0;
    const prev = nxt.board[cell];
    if (prev === PLAYER_X || prev === PLAYER_O) {
      nxt.boxedUnder[cell] = prev;
      nxt.overwritesPlayed++;
    }
    nxt.board[cell] = SQUARE;
    nxt.lastMoveWasSquare = !isOpeningSeed;
    nxt.squaresPlayed++;
    if (!isOpeningSeed) {
      if (rules.square_mode === "personal_pool") {
        if (mover === PLAYER_X) nxt.squaresXLeft--;
        else nxt.squaresOLeft--;
      } else if (rules.square_mode === "shared_pool") {
        nxt.sharedSquaresLeft--;
      }
    }
  }

  nxt.plies++;
  nxt.forcedPiece = null;
  nxt.lastRoll = null;
  nxt.lastMove = [kind, cell];

  const { winner, winningLine, cleared } = checkWinnerAfterMove(nxt.board, rules, cell, mover, kind);
  if (cleared.length > 0) {
    for (const idx of cleared) {
      nxt.board[idx] = EMPTY;
      nxt.boxedUnder[idx] = EMPTY;
    }
    nxt.lastCleared = cleared;
    nxt.clearsTriggered++;
    if (rules.square_mode === "shared_pool") {
      nxt.sharedSquaresLeft = Math.min(rules.shared_squares, nxt.sharedSquaresLeft + cleared.length);
    } else if (rules.square_mode === "personal_pool") {
      if (mover === PLAYER_X) nxt.squaresXLeft = Math.min(rules.squares_x, nxt.squaresXLeft + 1);
      else nxt.squaresOLeft = Math.min(rules.squares_o, nxt.squaresOLeft + 1);
    }
  }

  if (winner !== null) {
    nxt.winner = winner;
    nxt.winningLine = winningLine;
    return nxt;
  }

  const maxPlies = rules.max_plies || 64;
  if (nxt.plies >= maxPlies) {
    nxt.winner = 0;
    return nxt;
  }

  nxt.currentPlayer = -mover;
  if (resolveRoll && isStochastic(rules)) {
    resolveChance(nxt);
  }
  if (legalMoves(nxt).length === 0) {
    nxt.winner = 0;
  }
  return nxt;
}
