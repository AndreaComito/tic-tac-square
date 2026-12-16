import {
  EMPTY,
  MOVE_OWN,
  MOVE_SQUARE,
  PLAYER_O,
  PLAYER_X,
  SQUARE,
  applyMove,
  canAttemptSquare,
  cloneState,
  gravityLandingCell,
  isStochastic,
  legalMoves,
  newGame,
} from "./engine.js";
import { chooseAIMove, evaluatePositionForX } from "./ai.js";
import { GravityBoard3D } from "./board3d.js";

// Curated Top 5 100% Symmetric Winners (both X and O have equal agency with □)
const FEATURED_SYMMETRIC = [
  { id: "r3_grav_5x5k4_cad3_wild", label: "Gravità 5×5 · Cadenza 3" },
  { id: "r3_grav_5x5k4_p2_box_opp_wild", label: "Gravità 5×5 · Inquadra 2□" },
  { id: "r3_grav_5x5k4_p2_wild", label: "Gravità 5×5 · 2□ Jolly" },
  { id: "4x4k4_cadence3_wild", label: "4×4 Libero · Cadenza 3" },
  { id: "r2_5x5k4_s3_box_opp_wild_nowin", label: "5×5 Libero · 3□ Condivisi" },
];

const DEFAULT_VARIANT_ID = "r3_grav_5x5k4_cad3_wild";

// Data stores
let simData = null;
let catalogById = new Map();
let reportById = new Map();
let mctsById = new Map();

// Settings
const settings = {
  mode: "ai", // "ai" | "pvp"
  humanSide: PLAYER_X, // PLAYER_X (1) | PLAYER_O (-1)
  starter: PLAYER_X, // PLAYER_X (1) | PLAYER_O (-1)
  difficulty: "hard", // "easy" | "medium" | "hard"
};

// Live game state
let currentRules = null;
let gameState = null;
let history = [];
let selectedPiece = MOVE_OWN;
let hintMove = null;
let aiTimer = null;
let prefer3DForGravity = true;
let board3D = null;
let board3DFailed = false;

// In-place 2D grid cache (prevents DOM teardown & mobile scroll jumping!)
let board2DSize = 0;
let board2DCells = [];
let board2DCellMoves = [];
let board2DCellVisualKey = [];
let board2DHoveredTarget = -1;

// DOM elements
const elBoard = document.getElementById("board");
const elBoard3DWrap = document.getElementById("board-3d-wrap");
const elBoard3D = document.getElementById("board-3d");
const elViewToggle = document.getElementById("view-toggle");
const elVariantPills = document.getElementById("variant-pills");
const elVariantSelect = document.getElementById("variant-select");
const elRuleSummaryLine = document.getElementById("rule-summary-line");

const elDrawerMore = document.getElementById("drawer-more");
const elDrawerRules = document.getElementById("drawer-rules");
const elBtnMore = document.getElementById("btn-toggle-more");
const elBtnRules = document.getElementById("btn-toggle-rules");

const elCardX = document.getElementById("card-x");
const elCardO = document.getElementById("card-o");
const elLabelX = document.getElementById("label-x");
const elLabelO = document.getElementById("label-o");
const elPoolX = document.getElementById("pool-x");
const elPoolO = document.getElementById("pool-o");
const elStatusMain = document.getElementById("status-main");
const elStatusSub = document.getElementById("status-sub");
const elNoticeBar = document.getElementById("notice-bar");

const elPieceSwitch = document.getElementById("piece-switch");
const elBtnOwn = document.getElementById("btn-own");
const elBtnSq = document.getElementById("btn-sq");
const elOwnSym = document.getElementById("own-sym");
const elOwnTxt = document.getElementById("own-txt");
const elSqTxt = document.getElementById("sq-txt");

const elEvalFill = document.getElementById("eval-fill");
const elEvalNum = document.getElementById("eval-num");

// Crisp geometric SVGs
function svgX(cls = "") {
  return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--x)" stroke-width="6.5" stroke-linecap="round">
    <path d="M16 16 L48 48" />
    <path d="M48 16 L16 48" />
  </svg>`;
}

function svgO(cls = "") {
  return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--o)" stroke-width="6.5" stroke-linecap="round">
    <circle cx="32" cy="32" r="18.5" />
  </svg>`;
}

function svgSquare(isWall, cls = "") {
  if (isWall) {
    return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--sq)" stroke-width="5.2" stroke-linejoin="round">
      <rect x="11" y="11" width="42" height="42" rx="6" fill="rgba(30,41,59,0.12)" />
      <path d="M16 24 L24 16 M16 40 L40 16 M20 48 L48 20 M34 48 L48 34" stroke-width="2.4" opacity="0.45" />
    </svg>`;
  }
  return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--sq)" stroke-width="5.5" stroke-linejoin="round">
    <rect x="11" y="11" width="42" height="42" rx="6" />
    <rect x="19" y="19" width="26" height="26" rx="3" stroke-width="2" stroke-dasharray="4 3" opacity="0.5" />
  </svg>`;
}

function isHumanTurn() {
  if (!gameState || gameState.winner !== null) return false;
  if (settings.mode === "pvp") return true;
  return gameState.currentPlayer === settings.humanSide;
}

function cancelAI() {
  if (aiTimer !== null) {
    clearTimeout(aiTimer);
    aiTimer = null;
  }
}

function startNewGame(rules) {
  cancelAI();
  currentRules = rules;
  gameState = newGame(rules, true, settings.starter);
  history = [];
  hintMove = null;
  selectedPiece = MOVE_OWN;
  renderVariantMeta();
  renderAll();
  maybeScheduleAI();
}

function describeRuleBullets(r) {
  const out = [];
  out.push(
    r.gravity
      ? `Griglia ${r.board_size}×${r.board_size} con gravità (le pedine cadono in basso), vince chi allinea ${r.win_length} simboli.`
      : `Griglia libera ${r.board_size}×${r.board_size}, vince chi allinea ${r.win_length} simboli.`
  );

  const roles = {
    none: "Nessun quadrato neutro (Tris classico).",
    wall: "Il quadrato □ è un muro neutro che blocca sia X che O.",
    wildcard: "Il quadrato □ è un jolly neutro per entrambi (serve almeno 1 propria pedina nella linea).",
    wildcard_single: "Il quadrato □ è un jolly neutro (massimo 1 □ per linea vincente).",
    wildcard_pure_win: "Il quadrato □ è un jolly neutro; anche una linea di soli □ fa vincere chi la completa.",
    misere_square: "Il quadrato □ è un jolly, ma allineare una fila di soli □ fa perdere subito!",
    line_clear: "Allineare una fila di □ li cancella dalla griglia (gomma).",
  };
  out.push(roles[r.square_role] || r.square_role);

  if (r.square_role !== "none") {
    const places = {
      empty_only: r.gravity ? "Il □ cade nella colonna scelta come una pedina." : "Puoi disegnare □ solo su celle vuote.",
      overwrite_any: "Puoi disegnare □ su celle vuote oppure sopra qualsiasi X o O.",
      overwrite_opponent: "Puoi disegnare □ su celle vuote o sopra una pedina avversaria.",
      overwrite_piece_only: "Puoi disegnare □ solo sopra una pedina già posata.",
      overwrite_opponent_only: "Puoi disegnare □ solo sopra una pedina avversaria per convertirla.",
    };
    out.push(places[r.square_placement] || r.square_placement);

    if (r.square_mode === "cadence") {
      out.push(`Cadenza fissa: ogni ${r.cadence_n}ª mossa della partita è un □ obbligatorio.`);
    } else if (r.square_mode === "personal_pool") {
      out.push(`Pool personale: ${r.squares_x} □ per X e ${r.squares_o} □ per O.`);
    } else if (r.square_mode === "shared_pool") {
      out.push(`Pool condiviso: ${r.shared_squares} □ totali tra i due giocatori.`);
    } else if (r.square_mode === "cooldown") {
      out.push("□ illimitati, ma mai due turni consecutivi.");
    } else if (r.square_mode === "die_forced") {
      out.push(`Lancio aleatorio (${Math.round(r.forced_prob * 100)}% turno □ obbligatorio).`);
    }
    if (r.first_move_is_square) out.push("Mossa 1: chi inizia posiziona un □ neutro di apertura.");
    if (r.no_win_on_square_turn) out.push("Non puoi vincere nello stesso turno in cui disegni un □.");
    if (r.center_starts_square) out.push("La casella centrale nasce già con un □.");
  }
  return out;
}

function renderVariantMeta() {
  const r = currentRules;
  elRuleSummaryLine.textContent = r.description;

  // Highlight featured pill
  elVariantPills.querySelectorAll(".v-pill").forEach((b) => {
    b.classList.toggle("active", b.dataset.id === r.id);
  });

  // Details drawer content
  document.getElementById("detail-title").textContent = r.name;
  document.getElementById("detail-bullets").innerHTML = describeRuleBullets(r)
    .map((b) => `<li>${b}</li>`)
    .join("");

  const rep = reportById.get(r.id);
  const mcts = mctsById.get(r.id);
  const scoreEl = document.getElementById("detail-score");
  const metricsEl = document.getElementById("detail-metrics");
  if (rep) {
    scoreEl.textContent = `Indice ${rep.overall_score.toFixed(1)}/100`;
    scoreEl.classList.remove("hidden");
    const s = rep.strong_stats;
    const chips = [
      `Pareggi AB: ${(s.draw_rate * 100).toFixed(0)}%`,
      `X/O AB: ${(s.x_win_rate * 100).toFixed(0)}% / ${(s.o_win_rate * 100).toFixed(0)}%`,
      `Skill AB: ${(rep.strong_vs_tactical * 100).toFixed(0)}%`,
    ];
    if (mcts) {
      const ms = mcts.mcts_selfplay;
      chips.push(`MCTS X/D/O: ${(ms.x_win_rate * 100).toFixed(0)}/${(ms.draw_rate * 100).toFixed(0)}/${(ms.o_win_rate * 100).toFixed(0)}%`);
      chips.push(`MCTS Skill: ${(mcts.mcts_vs_tactical * 100).toFixed(0)}%`);
    }
    metricsEl.innerHTML = chips.map((c) => `<span class="metric-chip">${c}</span>`).join("");
  } else {
    scoreEl.textContent = "Custom";
    scoreEl.classList.remove("hidden");
    metricsEl.innerHTML = `<span class="metric-chip">Variante personalizzata</span>`;
  }
}

function syncPieceSelection(moves) {
  const hasOwn = moves.some((m) => m[0] === MOVE_OWN);
  const hasSq = moves.some((m) => m[0] === MOVE_SQUARE);
  if (!hasOwn && hasSq) selectedPiece = MOVE_SQUARE;
  else if (hasOwn && !hasSq) selectedPiece = MOVE_OWN;
  else if (selectedPiece === MOVE_SQUARE && !hasSq) selectedPiece = MOVE_OWN;
}

function squareDots(count, max = 5) {
  if (count <= 0) return "0 □";
  if (count <= max) return "□ ".repeat(count).trim();
  return `${count} □`;
}

function renderAll() {
  const s = gameState;
  const r = s.rules;
  const n = r.board_size;
  const moves = legalMoves(s);
  const humanCanAct = isHumanTurn();
  const [, mustSq] = canAttemptSquare(s);
  const ownMoves = new Set(moves.filter((m) => m[0] === MOVE_OWN).map((m) => m[1]));
  const sqMoves = new Set(moves.filter((m) => m[0] === MOVE_SQUARE).map((m) => m[1]));

  syncPieceSelection(moves);

  // Player cards
  if (settings.mode === "ai") {
    elLabelX.textContent = settings.humanSide === PLAYER_X ? "Tu (X)" : "AI (X)";
    elLabelO.textContent = settings.humanSide === PLAYER_O ? "Tu (O)" : "AI (O)";
  } else {
    elLabelX.textContent = "Giocatore X";
    elLabelO.textContent = "Giocatore O";
  }

  elCardX.classList.toggle("active-turn", s.winner === null && s.currentPlayer === PLAYER_X);
  elCardO.classList.toggle("active-turn", s.winner === null && s.currentPlayer === PLAYER_O);

  if (r.square_mode === "personal_pool") {
    elPoolX.textContent = squareDots(s.squaresXLeft);
    elPoolO.textContent = squareDots(s.squaresOLeft);
  } else {
    elPoolX.textContent = "";
    elPoolO.textContent = "";
  }

  // Center status
  if (s.winner === PLAYER_X) {
    elStatusMain.textContent = "Vince X";
    elStatusSub.textContent = `${s.plies} mosse`;
  } else if (s.winner === PLAYER_O) {
    elStatusMain.textContent = "Vince O";
    elStatusSub.textContent = `${s.plies} mosse`;
  } else if (s.winner === 0) {
    elStatusMain.textContent = "Pareggio";
    elStatusSub.textContent = `${s.plies} mosse`;
  } else {
    elStatusMain.textContent = humanCanAct ? `Mossa ${s.plies + 1}` : "AI pensa…";
    if (r.square_mode === "cadence") {
      if (mustSq && sqMoves.size > 0) {
        elStatusSub.textContent = "Turno □!";
      } else {
        const rem = r.cadence_n - ((s.plies + 1) % r.cadence_n);
        elStatusSub.textContent = `□ tra ${rem}`;
      }
    } else if (r.square_mode === "shared_pool") {
      elStatusSub.textContent = `Pool: ${squareDots(s.sharedSquaresLeft)}`;
    } else if (r.square_mode === "cooldown") {
      elStatusSub.textContent = s.lastMoveWasSquare ? "Cooldown □" : "□ pronto";
    } else {
      elStatusSub.textContent = `Linea da ${r.win_length}`;
    }
  }

  // Fixed-height contextual status bar (ALWAYS visible -> 0px layout shift!)
  elNoticeBar.className = "notice-bar";
  if (s.winner === PLAYER_X) {
    elNoticeBar.textContent = "Vittoria di X!";
    elNoticeBar.classList.add("win");
  } else if (s.winner === PLAYER_O) {
    elNoticeBar.textContent = "Vittoria di O!";
    elNoticeBar.classList.add("win");
  } else if (s.winner === 0) {
    elNoticeBar.textContent = "Partita patta — nessuno spazio rimasto.";
    elNoticeBar.classList.add("draw");
  } else if (r.first_move_is_square && s.plies === 0) {
    elNoticeBar.textContent = "Apertura: posiziona il □ neutro iniziale.";
  } else if (mustSq && sqMoves.size > 0) {
    if (isStochastic(r) && s.lastRoll) {
      elNoticeBar.textContent = `Lancio (${s.lastRoll.value}): turno □ obbligatorio!`;
    } else {
      elNoticeBar.textContent = `Mossa ${s.plies + 1}: turno □ obbligatorio!`;
    }
  } else if (s.lastCleared.length > 0) {
    elNoticeBar.textContent = `Linea di □ cancellata (${s.lastCleared.length} celle liberate).`;
  } else {
    elNoticeBar.classList.add("neutral");
    const curName = s.currentPlayer === PLAYER_X ? "X" : "O";
    if (!humanCanAct) {
      elNoticeBar.textContent = `AI (${curName}) sta calcolando la mossa…`;
    } else if (selectedPiece === MOVE_SQUARE) {
      elNoticeBar.textContent =
        r.square_placement === "overwrite_opponent_only"
          ? "Tocca una pedina avversaria per inquadrarla con □."
          : "Scegli dove disegnare il quadrato □.";
    } else if (r.square_mode === "cadence") {
      const rem = r.cadence_n - ((s.plies + 1) % r.cadence_n);
      elNoticeBar.textContent = `Turno di ${curName} · Prossimo □ tra ${rem} ${rem === 1 ? "mossa" : "mosse"}`;
    } else {
      elNoticeBar.textContent = r.gravity
        ? `Turno di ${curName} · Scegli una colonna`
        : `Turno di ${curName} · Scegli una casella`;
    }
  }

  // Piece switch bar (hide completely if classic Tris with no squares)
  if (r.square_role === "none") {
    elPieceSwitch.classList.add("hidden");
  } else {
    elPieceSwitch.classList.remove("hidden");
    const curX = s.currentPlayer === PLAYER_X;
    elOwnSym.textContent = curX ? "✕" : "○";
    elOwnSym.className = `sw-sym ${curX ? "c-x" : "c-o"}`;
    elOwnTxt.textContent = r.gravity ? `Fai cadere ${curX ? "X" : "O"}` : `Piazza ${curX ? "X" : "O"}`;

    let sqTxt = r.square_placement === "overwrite_opponent_only" ? "Inquadra □" : "Disegna □";
    if (r.square_mode === "personal_pool") {
      sqTxt += ` (${curX ? s.squaresXLeft : s.squaresOLeft})`;
    } else if (r.square_mode === "shared_pool") {
      sqTxt += ` (${s.sharedSquaresLeft})`;
    }
    elSqTxt.textContent = sqTxt;

    elBtnOwn.disabled = s.winner !== null || ownMoves.size === 0 || !humanCanAct;
    elBtnSq.disabled = s.winner !== null || sqMoves.size === 0 || !humanCanAct;
    elBtnOwn.classList.toggle("active", selectedPiece === MOVE_OWN && !elBtnOwn.disabled);
    elBtnSq.classList.toggle("active", selectedPiece === MOVE_SQUARE && !elBtnSq.disabled);
    elBtnSq.classList.toggle("sq-active", selectedPiece === MOVE_SQUARE && !elBtnSq.disabled);
  }

  // Toggle 3D Three.js Forza-4 view vs 2D grid
  const use3D = Boolean(r.gravity) && prefer3DForGravity && !board3DFailed;
  elViewToggle.classList.toggle("hidden", !r.gravity || board3DFailed);
  elViewToggle.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === (use3D ? "3d" : "2d"));
  });

  if (use3D) {
    elBoard.classList.add("hidden");
    elBoard3DWrap.classList.remove("hidden");
    ensureBoard3DAndSync({
      state: s,
      humanCanAct,
      selectedPiece,
      ownMoves,
      sqMoves,
      hintMove,
    });
  } else {
    elBoard3DWrap.classList.add("hidden");
    elBoard.classList.remove("hidden");
    renderBoard2D(s, r, n, humanCanAct, ownMoves, sqMoves);
  }

  // Eval bar
  const ev = evaluatePositionForX(s);
  elEvalFill.style.width = `${Math.round(((ev + 1) / 2) * 100)}%`;
  elEvalNum.textContent = (ev >= 0 ? "+" : "") + ev.toFixed(2);

  // Action buttons
  document.getElementById("btn-undo").disabled = history.length === 0;
  document.getElementById("btn-hint").disabled = s.winner !== null || !humanCanAct;
}

function ensureBoard3DAndSync(ctx) {
  if (!board3D) {
    board3D = new GravityBoard3D(elBoard3D, (mv) => handleHumanMove(mv));
  }
  if (board3D.ready) {
    board3D._onResize();
    board3D.syncState(ctx);
  } else {
    board3D
      .init()
      .then((ok) => {
        if (!ok) {
          board3DFailed = true;
          renderAll();
          return;
        }
        board3D._onResize();
        // Re-sync with latest live state in case something changed while loading Three.js
        renderAll();
      })
      .catch((err) => {
        console.warn("3D view unavailable, falling back to 2D:", err);
        board3DFailed = true;
        renderAll();
      });
  }
}

function clear2DGravityHover() {
  if (board2DHoveredTarget !== -1 && board2DCells[board2DHoveredTarget]) {
    board2DCells[board2DHoveredTarget].classList.remove("gravity-target", "gravity-target-sq");
  }
  board2DHoveredTarget = -1;
}

function ensureBoard2DDOM(n) {
  if (board2DSize === n && board2DCells.length === n * n) return;
  board2DSize = n;
  board2DCells = [];
  board2DCellMoves = new Array(n * n).fill(null);
  board2DCellVisualKey = new Array(n * n).fill("");
  board2DHoveredTarget = -1;

  elBoard.style.gridTemplateColumns = `repeat(${n}, minmax(0, 1fr))`;
  elBoard.style.gridTemplateRows = `repeat(${n}, minmax(0, 1fr))`;
  elBoard.innerHTML = "";

  for (let i = 0; i < n * n; i++) {
    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "cell";
    cell.dataset.idx = String(i);
    board2DCells.push(cell);
    elBoard.appendChild(cell);
  }
}

function renderBoard2D(s, r, n, humanCanAct, ownMoves, sqMoves) {
  // Update existing cells IN PLACE (zero DOM teardown -> zero mobile scroll jump!)
  ensureBoard2DDOM(n);
  clear2DGravityHover();

  const winSet = new Set(s.winningLine || []);
  const isWallRole = r.square_role === "wall" || r.square_role === "line_clear";

  for (let i = 0; i < n * n; i++) {
    const cell = board2DCells[i];
    const v = s.board[i];
    const col = i % n;
    const landing = r.gravity ? gravityLandingCell(s.board, n, col) : i;

    // Resolve click action (supports smooth gravity column clicking & direct enemy boxing!)
    let clickMove = null;
    if (humanCanAct) {
      if (selectedPiece === MOVE_OWN) {
        if (r.gravity && v === EMPTY && landing !== -1 && ownMoves.has(landing)) {
          clickMove = [MOVE_OWN, landing];
        } else if (ownMoves.has(i)) {
          clickMove = [MOVE_OWN, i];
        } else if ((v === PLAYER_X || v === PLAYER_O) && sqMoves.has(i)) {
          clickMove = [MOVE_SQUARE, i];
        }
      } else {
        if (sqMoves.has(i)) {
          clickMove = [MOVE_SQUARE, i];
        } else if (r.gravity && v === EMPTY && landing !== -1 && sqMoves.has(landing)) {
          clickMove = [MOVE_SQUARE, landing];
        }
      }
    }
    board2DCellMoves[i] = clickMove;

    const isLast = s.lastMove && s.lastMove[1] === i;
    const classes = ["cell"];
    if (clickMove) {
      classes.push("playable");
      if (clickMove[0] === MOVE_SQUARE && (!r.gravity || clickMove[1] === i)) {
        classes.push("playable-sq");
      }
    }
    if (v === SQUARE) classes.push("square-cell");
    if (isLast) classes.push("last-move");
    if (winSet.has(i)) classes.push("win-cell");
    if (hintMove && hintMove[1] === i) classes.push("hint-cell");
    cell.className = classes.join(" ");

    // Only rewrite cell SVG when its visual content actually changed
    const under = s.boxedUnder[i];
    const visKey = `${v}|${under}|${isWallRole ? 1 : 0}`;
    if (board2DCellVisualKey[i] !== visKey) {
      board2DCellVisualKey[i] = visKey;
      const pop = isLast ? "mark-pop" : "";
      if (v === PLAYER_X) {
        cell.innerHTML = svgX(pop);
      } else if (v === PLAYER_O) {
        cell.innerHTML = svgO(pop);
      } else if (v === SQUARE) {
        let underHtml = "";
        if (under === PLAYER_X) underHtml = `<div class="under-mark">${svgX()}</div>`;
        else if (under === PLAYER_O) underHtml = `<div class="under-mark">${svgO()}</div>`;
        cell.innerHTML = underHtml + svgSquare(isWallRole, pop);
      } else {
        cell.innerHTML = "";
      }
    }
  }
}

function handleHumanMove(move) {
  if (!isHumanTurn()) return;
  history.push(cloneState(gameState));
  hintMove = null;
  gameState = applyMove(gameState, move, true);
  selectedPiece = MOVE_OWN;
  renderAll();
  maybeScheduleAI();
}

function maybeScheduleAI() {
  cancelAI();
  if (gameState.winner !== null || isHumanTurn()) return;
  aiTimer = setTimeout(() => {
    aiTimer = null;
    if (gameState.winner !== null || isHumanTurn()) return;
    const res = chooseAIMove(gameState, settings.difficulty);
    if (!res) return;
    history.push(cloneState(gameState));
    hintMove = null;
    gameState = applyMove(gameState, res.move, true);
    selectedPiece = MOVE_OWN;
    renderAll();
    maybeScheduleAI();
  }, 240);
}

function undoMove() {
  cancelAI();
  if (history.length === 0) return;
  hintMove = null;
  if (settings.mode === "ai") {
    while (history.length > 0) {
      gameState = history.pop();
      if (gameState.currentPlayer === settings.humanSide) break;
    }
  } else {
    gameState = history.pop();
  }
  selectedPiece = MOVE_OWN;
  renderAll();
  maybeScheduleAI();
}

function showHint() {
  if (!isHumanTurn()) return;
  const res = chooseAIMove(gameState, "hard");
  if (!res) return;
  hintMove = res.move;
  selectedPiece = res.move[0];
  renderAll();
}

function populateVariants() {
  elVariantPills.innerHTML = "";
  for (const item of FEATURED_SYMMETRIC) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "v-pill";
    btn.dataset.id = item.id;
    btn.textContent = item.label;
    btn.addEventListener("click", () => selectVariantById(item.id));
    elVariantPills.appendChild(btn);
  }

  elVariantSelect.innerHTML = "";
  const grpSym = document.createElement("optgroup");
  grpSym.label = "Simmetriche (X e O pari opportunità)";
  const grpOther = document.createElement("optgroup");
  grpOther.label = "Altre varianti (prototipi / asimmetriche / classiche)";

  for (const rep of simData.screening_reports) {
    const opt = document.createElement("option");
    opt.value = rep.variant_id;
    opt.textContent = `${rep.name} [${rep.overall_score.toFixed(1)}]`;
    if (rep.is_symmetric_agency && rep.category !== "baseline" && rep.category !== "user_prototype") {
      grpSym.appendChild(opt);
    } else {
      grpOther.appendChild(opt);
    }
  }
  elVariantSelect.appendChild(grpSym);
  elVariantSelect.appendChild(grpOther);
}

function selectVariantById(id) {
  const rules = catalogById.get(id);
  if (!rules) return;
  elVariantSelect.value = id;
  startNewGame(rules);
}

function renderResearchTable() {
  const tbody = document.getElementById("variants-tbody");
  const onlySym = document.getElementById("filter-sym").checked;
  const gridFilter = document.getElementById("filter-grid").value;
  const q = document.getElementById("filter-search").value.trim().toLowerCase();

  tbody.innerHTML = "";
  simData.screening_reports.forEach((rep, idx) => {
    if (onlySym && !rep.is_symmetric_agency) return;
    if (gridFilter !== "all" && String(rep.board_size) !== gridFilter) return;
    if (q && !rep.name.toLowerCase().includes(q) && !rep.variant_id.toLowerCase().includes(q)) return;

    const s = rep.strong_stats;
    const tag = rep.category === "baseline"
      ? `<span class="tag-sm">Classico</span>`
      : rep.category === "user_prototype"
        ? `<span class="tag-sm">Prototipo</span>`
        : rep.is_symmetric_agency
          ? `<span class="tag-sm sym">Simmetrica</span>`
          : `<span class="tag-sm asym">Asimmetrica</span>`;

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td><strong>${rep.name}</strong>${tag}</td>
      <td>${rep.board_size}×${rep.board_size} (k=${rep.win_length})${rep.gravity ? " · Grav." : ""}</td>
      <td><strong>${rep.overall_score.toFixed(1)}</strong></td>
      <td>${(s.draw_rate * 100).toFixed(0)}%</td>
      <td>${(s.x_win_rate * 100).toFixed(0)}% / ${(s.o_win_rate * 100).toFixed(0)}%</td>
      <td>${(rep.strong_vs_tactical * 100).toFixed(0)}%</td>
      <td>${s.avg_squares.toFixed(1)}</td>
      <td><button class="play-mini" type="button">Gioca</button></td>
    `;
    tr.querySelector(".play-mini").addEventListener("click", () => {
      switchTab("play");
      selectVariantById(rep.variant_id);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    tbody.appendChild(tr);
  });
}

function switchTab(name) {
  document.querySelectorAll(".nav-pill").forEach((b) => {
    const active = b.dataset.tab === name;
    b.classList.toggle("active", active);
    b.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${name}`);
  });
}

function syncSettingsUI() {
  document.getElementById("grp-human-side").classList.toggle("hidden", settings.mode !== "ai");
  document.getElementById("grp-difficulty").classList.toggle("hidden", settings.mode !== "ai");

  document.querySelectorAll(".seg").forEach((seg) => {
    const key = seg.dataset.setting;
    seg.querySelectorAll(".seg-btn").forEach((btn) => {
      const val = key === "humanSide" || key === "starter" ? Number(btn.dataset.val) : btn.dataset.val;
      btn.classList.toggle("active", settings[key] === val);
    });
  });
}

function buildCustomRules() {
  const size = Number(document.getElementById("lab-size").value);
  const k = Math.min(size, Number(document.getElementById("lab-k").value));
  const role = document.getElementById("lab-role").value;
  const placement = document.getElementById("lab-place").value;
  const mode = role === "none" ? "none" : document.getElementById("lab-mode").value;
  const p = Math.max(1, Number(document.getElementById("lab-param-a").value) || 2);
  const gravity = document.getElementById("lab-gravity").checked;
  const noWin = document.getElementById("lab-nowin").checked;
  const openingSq = document.getElementById("lab-opening-sq").checked;
  const centerSq = document.getElementById("lab-center").checked;

  return {
    id: "custom_rule",
    name: `Custom ${gravity ? "Gravità " : ""}${size}×${size} (k=${k})`,
    category: "custom",
    description: `Variante personalizzata ${gravity ? "con gravità " : ""}${size}×${size} (linea da ${k}).`,
    board_size: size,
    win_length: k,
    square_role: role,
    square_placement: placement,
    square_mode: mode,
    squares_x: mode === "personal_pool" ? p : 0,
    squares_o: mode === "personal_pool" ? p : 0,
    shared_squares: mode === "shared_pool" ? p : 0,
    forced_prob: mode === "die_forced" ? 1 / 3 : 0,
    cadence_n: mode === "cadence" ? Math.max(2, p) : 3,
    no_win_on_square_turn: noWin,
    no_square_first_move: false,
    center_starts_square: centerSq,
    first_move_is_square: openingSq,
    gravity,
    max_plies: 64,
  };
}

function wireEvents() {
  document.querySelectorAll(".nav-pill").forEach((b) => {
    b.addEventListener("click", () => switchTab(b.dataset.tab));
  });

  elBtnMore.addEventListener("click", () => {
    const open = elDrawerMore.classList.toggle("hidden") === false;
    elBtnMore.classList.toggle("open", open);
    elBtnMore.setAttribute("aria-expanded", String(open));
    if (open) elDrawerRules.classList.add("hidden");
  });

  elBtnRules.addEventListener("click", () => {
    const open = elDrawerRules.classList.toggle("hidden") === false;
    if (open) {
      elDrawerMore.classList.add("hidden");
      elBtnMore.classList.remove("open");
    }
  });

  elBtnOwn.addEventListener("click", () => {
    selectedPiece = MOVE_OWN;
    renderAll();
  });
  elBtnSq.addEventListener("click", () => {
    selectedPiece = MOVE_SQUARE;
    renderAll();
  });

  elViewToggle.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      prefer3DForGravity = btn.dataset.view === "3d";
      renderAll();
    });
  });

  // Single delegated handlers on the persistent 2D grid (zero focus/scroll jump!)
  elBoard.addEventListener("click", (e) => {
    const cell = e.target.closest(".cell");
    if (!cell) return;
    const idx = Number(cell.dataset.idx);
    const mv = board2DCellMoves[idx];
    if (mv) {
      cell.blur();
      handleHumanMove(mv);
    }
  });

  elBoard.addEventListener("pointerover", (e) => {
    const cell = e.target.closest(".cell");
    clear2DGravityHover();
    if (!cell || !gameState || !gameState.rules.gravity) return;
    const idx = Number(cell.dataset.idx);
    const mv = board2DCellMoves[idx];
    if (mv && gameState.board[idx] === EMPTY && mv[1] !== idx) {
      const targetEl = board2DCells[mv[1]];
      if (targetEl) {
        targetEl.classList.add(mv[0] === MOVE_SQUARE ? "gravity-target-sq" : "gravity-target");
        board2DHoveredTarget = mv[1];
      }
    }
  });

  elBoard.addEventListener("pointerleave", clear2DGravityHover);

  document.getElementById("btn-restart").addEventListener("click", () => startNewGame(currentRules));
  document.getElementById("btn-undo").addEventListener("click", undoMove);
  document.getElementById("btn-hint").addEventListener("click", showHint);

  elVariantSelect.addEventListener("change", () => selectVariantById(elVariantSelect.value));

  document.getElementById("btn-apply-custom").addEventListener("click", () => {
    elDrawerMore.classList.add("hidden");
    elBtnMore.classList.remove("open");
    startNewGame(buildCustomRules());
  });

  // Segmented controls
  document.querySelectorAll(".seg").forEach((seg) => {
    const key = seg.dataset.setting;
    seg.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = key === "humanSide" || key === "starter" ? Number(btn.dataset.val) : btn.dataset.val;
        if (settings[key] === val) return;
        settings[key] = val;
        // Intuitive UX: if user picks "Tu giochi: O" while on ply 0, also align starter?
        // Wait: keep "Tu giochi" and "Inizia" independent so user can either start as O OR play second as O!
        syncSettingsUI();
        if (key === "difficulty") {
          if (!isHumanTurn()) maybeScheduleAI();
        } else {
          startNewGame(currentRules);
        }
      });
    });
  });

  document.getElementById("filter-sym").addEventListener("change", renderResearchTable);
  document.getElementById("filter-grid").addEventListener("change", renderResearchTable);
  document.getElementById("filter-search").addEventListener("input", renderResearchTable);
}

async function init() {
  wireEvents();
  syncSettingsUI();
  const resp = await fetch("data/simulation_results.json");
  simData = await resp.json();
  for (const v of simData.variants_catalog) catalogById.set(v.id, v);
  for (const r of simData.screening_reports) reportById.set(r.variant_id, r);
  for (const m of simData.mcts_verification) mctsById.set(m.variant_id, m);

  populateVariants();
  renderResearchTable();
  selectVariantById(DEFAULT_VARIANT_ID);
}

init().catch((err) => {
  console.error(err);
  elStatusMain.textContent = "Errore caricamento";
});
