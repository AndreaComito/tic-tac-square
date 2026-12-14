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
  isStochastic,
  legalMoves,
  newGame,
} from "./engine.js";
import { chooseAIMove, evaluatePositionForX } from "./ai.js";

// Featured presets (top computational discoveries + key comparison prototypes)
const FEATURED_IDS = [
  { id: "r2_4x4k4_cadence4_over_wild_single", short: "🏆 Cadenza 4 · Sovrascrivi 4×4" },
  { id: "4x4k4_cadence3_wild", short: "🏆 Cadenza 3 · Jolly 4×4" },
  { id: "r2_5x5k4_asym_1_2_box_opp_wild_nowin", short: "🏆 Inquadra 5×5 (X:1 O:2)" },
  { id: "r2_4x4k4_asym_1_2_box_opp_wild_single", short: "🏆 Inquadra 4×4 (Skill 93%)" },
  { id: "r2_5x5k4_s3_box_opp_wild_nowin", short: "⭐ Pool 3 □ · 5×5" },
  { id: "4x4k3_s3_over_wall", short: "🧱 4×4 (k=3) Sigillo Muro" },
  { id: "proto_4x4k4_d6_wild", short: "🎲 Prototipo Dado 4×4" },
  { id: "classic_3x3", short: "Tris Classico 3×3" },
];

const DEFAULT_VARIANT_ID = "r2_4x4k4_cadence4_over_wild_single";

// App state
let simData = null;
let catalogById = new Map();
let reportById = new Map();
let mctsById = new Map();

let currentRules = null;
let gameState = null;
let history = [];
let selectedPiece = MOVE_OWN; // MOVE_OWN or MOVE_SQUARE
let hintMove = null;
let aiTimer = null;

// DOM refs
const elBoard = document.getElementById("board");
const elTurnBadge = document.getElementById("turn-badge");
const elMetaBadge = document.getElementById("meta-badge");
const elBtnOwn = document.getElementById("btn-piece-own");
const elBtnSq = document.getElementById("btn-piece-sq");
const elOwnIcon = document.getElementById("own-icon");
const elOwnLabel = document.getElementById("own-label");
const elSqLabel = document.getElementById("sq-label");
const elSpecialBanner = document.getElementById("special-banner");
const elEvalFill = document.getElementById("eval-fill");
const elEvalText = document.getElementById("eval-text");
const elTelemetry = document.getElementById("telemetry-strip");
const elVariantSelect = document.getElementById("variant-select");
const elQuickChips = document.getElementById("quick-chips");
const elPlayMode = document.getElementById("play-mode");
const elHumanSide = document.getElementById("human-side");
const elAiDifficulty = document.getElementById("ai-difficulty");
const elHumanSideWrap = document.getElementById("human-side-wrap");
const elAiDiffWrap = document.getElementById("ai-diff-wrap");

const elRuleName = document.getElementById("active-rule-name");
const elRuleScore = document.getElementById("active-rule-score");
const elRuleDesc = document.getElementById("active-rule-desc");
const elRuleBullets = document.getElementById("active-rule-bullets");
const elRuleMetrics = document.getElementById("active-rule-metrics");

// SVGs (hand-drawn pen-and-paper feel)
function svgX(cls = "") {
  return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--x-color)" stroke-width="6.5" stroke-linecap="round">
    <path d="M15 15 L49 49" />
    <path d="M49 15 L15 49" />
  </svg>`;
}

function svgO(cls = "") {
  return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--o-color)" stroke-width="6.5" stroke-linecap="round">
    <circle cx="32" cy="32" r="19" />
  </svg>`;
}

function svgSquare(isWall, cls = "") {
  if (isWall) {
    return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--sq-color)" stroke-width="5.2" stroke-linejoin="round">
      <rect x="10" y="10" width="44" height="44" rx="4" fill="rgba(47,56,52,0.12)" />
      <path d="M14 22 L22 14 M14 38 L38 14 M16 50 L50 16 M30 50 L50 30 M44 50 L50 44" stroke-width="2.4" opacity="0.5" />
    </svg>`;
  }
  return `<svg class="${cls}" viewBox="0 0 64 64" fill="none" stroke="var(--sq-color)" stroke-width="5.8" stroke-linejoin="round">
    <rect x="10" y="10" width="44" height="44" rx="4" />
    <rect x="17" y="17" width="30" height="30" rx="2" stroke-width="2" stroke-dasharray="4 3" opacity="0.55" />
  </svg>`;
}

function isHumanTurn() {
  if (!gameState || gameState.winner !== null) return false;
  const mode = elPlayMode.value;
  if (mode === "pvp") return true;
  if (mode === "aivai") return false;
  const humanSide = Number(elHumanSide.value);
  return gameState.currentPlayer === humanSide;
}

function cancelAITimer() {
  if (aiTimer !== null) {
    clearTimeout(aiTimer);
    aiTimer = null;
  }
}

function startNewGame(rules) {
  cancelAITimer();
  currentRules = rules;
  gameState = newGame(rules, true);
  history = [];
  hintMove = null;
  syncPieceSelection();
  renderRuleCard();
  renderAll();
  maybeScheduleAI();
}

function syncPieceSelection() {
  const moves = legalMoves(gameState);
  const hasOwn = moves.some((m) => m[0] === MOVE_OWN);
  const hasSq = moves.some((m) => m[0] === MOVE_SQUARE);
  if (!hasOwn && hasSq) selectedPiece = MOVE_SQUARE;
  else if (hasOwn && !hasSq) selectedPiece = MOVE_OWN;
  else if (selectedPiece === MOVE_SQUARE && !hasSq) selectedPiece = MOVE_OWN;
}

function describeRuleBullets(r) {
  const bullets = [];
  bullets.push(`Griglia ${r.board_size}×${r.board_size}, vince chi allinea ${r.win_length} simboli.`);

  const roleMap = {
    none: "Nessun quadrato neutro (Tris classico).",
    wall: "Il quadrato □ è un MURO neutro permanente: blocca sia X che O.",
    wildcard: "Il quadrato □ è un JOLLY neutro per entrambi (serve almeno 1 propria pedina nella linea).",
    wildcard_single: "Il quadrato □ è un JOLLY neutro (massimo 1 □ conteggiabile in ogni linea vincente).",
    wildcard_pure_win: "Il quadrato □ è un JOLLY neutro; anche una linea di soli □ fa vincere chi la completa.",
    misere_square: "Il quadrato □ è un JOLLY, ma chi completa una linea di soli □ PERDE subito!",
    line_clear: "Il quadrato □ è un muro; allineare una fila di □ li cancella (gomma).",
  };
  bullets.push(roleMap[r.square_role] || r.square_role);

  if (r.square_role !== "none") {
    const placeMap = {
      empty_only: "Puoi disegnare □ solo su celle vuote.",
      overwrite_any: "Puoi disegnare □ su celle vuote oppure sopra qualsiasi X o O (senza gomma!).",
      overwrite_opponent: "Puoi disegnare □ su celle vuote o sopra una pedina avversaria.",
      overwrite_piece_only: "Puoi disegnare □ solo attorno a una X o O già presente.",
      overwrite_opponent_only: "Puoi disegnare □ solo attorno a una pedina avversaria per neutralizzarla.",
    };
    bullets.push(placeMap[r.square_placement] || r.square_placement);

    if (r.square_mode === "cadence") {
      bullets.push(`Cadenza fissa: ogni ${r.cadence_n}ª mossa della partita deve essere un □.`);
    } else if (r.square_mode === "personal_pool") {
      bullets.push(`Pool personale: X ha ${r.squares_x} □, O ha ${r.squares_o} □ da usare liberamente.`);
    } else if (r.square_mode === "shared_pool") {
      bullets.push(`Pool condiviso: ${r.shared_squares} □ totali contesi tra entrambi i giocatori.`);
    } else if (r.square_mode === "cooldown") {
      bullets.push("□ illimitati, ma non è possibile giocare due □ in due turni consecutivi.");
    } else if (r.square_mode === "die_forced") {
      const pct = Math.round(r.forced_prob * 100);
      bullets.push(`Alea: lancio automatico (${pct}% probabilità di turno □ obbligatorio).`);
    }
    if (r.no_win_on_square_turn) {
      bullets.push("Regola anti-snipe: non puoi vincere direttamente nel turno in cui disegni un □.");
    }
    if (r.center_starts_square) {
      bullets.push("La casella centrale inizia già con un □ pre-disegnato.");
    }
  }
  return bullets;
}

function renderRuleCard() {
  const r = currentRules;
  elRuleName.textContent = r.name;
  elRuleDesc.textContent = r.description;
  elRuleBullets.innerHTML = describeRuleBullets(r)
    .map((b) => `<li>${b}</li>`)
    .join("");

  const rep = reportById.get(r.id);
  const mcts = mctsById.get(r.id);
  if (rep) {
    elRuleScore.textContent = `Score ${rep.overall_score.toFixed(1)}/100`;
    elRuleScore.style.display = "inline-block";
    const s = rep.strong_stats;
    const pills = [
      `Pareggi: ${(s.draw_rate * 100).toFixed(0)}%`,
      `X/O: ${(s.x_win_rate * 100).toFixed(0)}% / ${(s.o_win_rate * 100).toFixed(0)}%`,
      `Skill AB: ${(rep.strong_vs_tactical * 100).toFixed(0)}%`,
      `Carta&Penna: ${(rep.pen_and_paper_score * 100).toFixed(0)}%`,
      `Mosse medie: ${s.avg_plies.toFixed(1)}`,
    ];
    if (mcts) {
      const ms = mcts.mcts_selfplay;
      pills.push(`MCTS X/D/O: ${(ms.x_win_rate * 100).toFixed(0)}/${(ms.draw_rate * 100).toFixed(0)}/${(ms.o_win_rate * 100).toFixed(0)}%`);
    }
    elRuleMetrics.innerHTML = pills.map((p) => `<span class="metric-pill">${p}</span>`).join("");
  } else {
    elRuleScore.textContent = "Custom";
    elRuleScore.style.display = "inline-block";
    elRuleMetrics.innerHTML = `<span class="metric-pill">Regola personalizzata nel Rule Lab</span>`;
  }

  // Highlight active quick chip
  for (const btn of elQuickChips.querySelectorAll(".chip-btn")) {
    btn.classList.toggle("active", btn.dataset.id === r.id);
  }
}

function renderAll() {
  const s = gameState;
  const r = s.rules;
  const n = r.board_size;
  const moves = legalMoves(s);
  const humanCanAct = isHumanTurn();
  const [canSq, mustSq] = canAttemptSquare(s);
  const ownMoves = new Set(moves.filter((m) => m[0] === MOVE_OWN).map((m) => m[1]));
  const sqMoves = new Set(moves.filter((m) => m[0] === MOVE_SQUARE).map((m) => m[1]));

  syncPieceSelection();

  // Status badge
  elTurnBadge.className = "turn-badge";
  if (s.winner === PLAYER_X) {
    elTurnBadge.textContent = "🏆 Vittoria di X!";
    elTurnBadge.classList.add("turn-win");
  } else if (s.winner === PLAYER_O) {
    elTurnBadge.textContent = "🏆 Vittoria di O!";
    elTurnBadge.classList.add("turn-win");
  } else if (s.winner === 0) {
    elTurnBadge.textContent = "🤝 Pareggio";
    elTurnBadge.classList.add("turn-draw");
  } else {
    const pName = s.currentPlayer === PLAYER_X ? "X" : "O";
    const who = humanCanAct ? `Turno di ${pName}` : `AI (${pName}) sta pensando…`;
    elTurnBadge.textContent = who;
    elTurnBadge.classList.add(s.currentPlayer === PLAYER_X ? "turn-x" : "turn-o");
  }

  elMetaBadge.textContent = `Mossa ${s.plies + (s.winner === null ? 1 : 0)} · Linea da ${r.win_length}`;

  // Piece selector buttons
  const curIsX = s.currentPlayer === PLAYER_X;
  elOwnIcon.textContent = curIsX ? "✕" : "○";
  elOwnIcon.className = `sym ${curIsX ? "sym-x" : "sym-o"}`;
  elOwnLabel.textContent = `Piazza ${curIsX ? "X" : "O"}`;

  let sqSuffix = "";
  if (r.square_mode === "personal_pool") {
    const left = curIsX ? s.squaresXLeft : s.squaresOLeft;
    sqSuffix = ` (${left})`;
  } else if (r.square_mode === "shared_pool") {
    sqSuffix = ` (${s.sharedSquaresLeft})`;
  }
  elSqLabel.textContent = `Disegna □${sqSuffix}`;

  elBtnOwn.disabled = s.winner !== null || ownMoves.size === 0 || !humanCanAct;
  elBtnSq.disabled = s.winner !== null || sqMoves.size === 0 || !humanCanAct;
  elBtnOwn.classList.toggle("active", selectedPiece === MOVE_OWN && !elBtnOwn.disabled);
  elBtnSq.classList.toggle("active", selectedPiece === MOVE_SQUARE && !elBtnSq.disabled);

  // Special banner (forced cadence, die roll, clear notice, cooldown)
  let bannerText = "";
  if (s.winner === null) {
    if (r.square_mode === "cadence") {
      if (mustSq && sqMoves.size > 0) {
        bannerText = `⚡ Mossa ${s.plies + 1} (Cadenza ${r.cadence_n}): devi disegnare un quadrato □!`;
      } else {
        const rem = r.cadence_n - ((s.plies + 1) % r.cadence_n);
        bannerText = `Prossimo quadrato □ obbligatorio tra ${rem} ${rem === 1 ? "mossa" : "mosse"}.`;
      }
    } else if (isStochastic(r) && s.lastRoll) {
      if (s.lastRoll.type === "die") {
        bannerText =
          s.forcedPiece === MOVE_SQUARE
            ? `🎲 Dado d6: uscito ${s.lastRoll.value} → OBBLIGO di piazzare □!`
            : `🎲 Dado d6: uscito ${s.lastRoll.value} → piazza la tua pedina.`;
      } else if (s.lastRoll.type === "coin") {
        bannerText =
          s.forcedPiece === MOVE_SQUARE
            ? `🪙 Moneta: uscito □ → OBBLIGO di piazzare □!`
            : `🪙 Moneta: piazza la tua pedina.`;
      }
    } else if (r.square_mode === "cooldown" && s.lastMoveWasSquare) {
      bannerText = "⏳ Cooldown attivo: il turno precedente era □, ora devi piazzare X/O.";
    } else if (s.lastCleared.length > 0) {
      bannerText = `🧽 Linea di □ cancellata con la gomma! (${s.lastCleared.length} celle liberate)`;
    } else if (selectedPiece === MOVE_SQUARE && r.square_placement === "overwrite_opponent_only") {
      bannerText = "Modalità □ attiva: clicca una pedina avversaria per inquadrarla!";
    } else if (selectedPiece === MOVE_SQUARE && r.square_placement === "overwrite_any") {
      bannerText = "Modalità □ attiva: clicca una cella vuota oppure una X/O per inquadrarla!";
    }
  }
  if (bannerText) {
    elSpecialBanner.textContent = bannerText;
    elSpecialBanner.classList.remove("hidden");
  } else {
    elSpecialBanner.classList.add("hidden");
  }

  // Board grid
  elBoard.style.gridTemplateColumns = `repeat(${n}, minmax(0, 1fr))`;
  elBoard.style.gridTemplateRows = `repeat(${n}, minmax(0, 1fr))`;
  elBoard.innerHTML = "";
  const winSet = new Set(s.winningLine || []);
  const isWallRole = r.square_role === "wall" || r.square_role === "line_clear";

  for (let i = 0; i < n * n; i++) {
    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "cell";
    cell.dataset.idx = String(i);

    const v = s.board[i];
    const isLast = s.lastMove && s.lastMove[1] === i;
    const isWin = winSet.has(i);
    const isHint = hintMove && hintMove[1] === i;

    // Determine if cell is clickable under selectedPiece (or direct smart-click on enemy when boxing)
    let canClickOwn = humanCanAct && selectedPiece === MOVE_OWN && ownMoves.has(i);
    let canClickSq = humanCanAct && selectedPiece === MOVE_SQUARE && sqMoves.has(i);
    // Smart shortcut: if user is in OWN mode and clicks an enemy piece that is ONLY legal as a square overwrite, allow it smoothly!
    const smartBoxShortcut =
      humanCanAct &&
      selectedPiece === MOVE_OWN &&
      !ownMoves.has(i) &&
      sqMoves.has(i) &&
      (v === PLAYER_X || v === PLAYER_O);

    if (canClickOwn) cell.classList.add("playable");
    else if (canClickSq || smartBoxShortcut) cell.classList.add("playable", "playable-sq");
    else cell.classList.add("not-playable");

    if (isLast) cell.classList.add("last-move");
    if (isWin) cell.classList.add("win-cell");
    if (isHint) cell.classList.add("hint-cell");

    const popCls = isLast ? "mark-pop" : "";
    if (v === PLAYER_X) {
      cell.innerHTML = svgX(popCls);
    } else if (v === PLAYER_O) {
      cell.innerHTML = svgO(popCls);
    } else if (v === SQUARE) {
      cell.classList.add("square-cell");
      const under = s.boxedUnder[i];
      let underHtml = "";
      if (under === PLAYER_X) underHtml = `<div class="under-mark">${svgX()}</div>`;
      else if (under === PLAYER_O) underHtml = `<div class="under-mark">${svgO()}</div>`;
      cell.innerHTML = underHtml + svgSquare(isWallRole, popCls);
    }

    if (canClickOwn || canClickSq || smartBoxShortcut) {
      cell.addEventListener("click", () => {
        const kind = canClickSq || smartBoxShortcut ? MOVE_SQUARE : MOVE_OWN;
        handleHumanMove([kind, i]);
      });
    }

    elBoard.appendChild(cell);
  }

  // Eval bar
  const ev = evaluatePositionForX(s); // [-1, 1]
  const pctX = Math.round(((ev + 1) / 2) * 100);
  elEvalFill.style.width = `${pctX}%`;
  elEvalText.textContent = (ev >= 0 ? "+" : "") + ev.toFixed(2);

  // Undo & Hint button state
  document.getElementById("btn-undo").disabled = history.length === 0;
  document.getElementById("btn-hint").disabled = s.winner !== null || !humanCanAct;

  // Telemetry strip
  const chips = [];
  if (r.square_mode === "personal_pool") {
    chips.push(`□ rimasti X: ${s.squaresXLeft}`);
    chips.push(`□ rimasti O: ${s.squaresOLeft}`);
  } else if (r.square_mode === "shared_pool") {
    chips.push(`Pool condiviso □: ${s.sharedSquaresLeft}/${r.shared_squares}`);
  } else if (r.square_mode === "cadence") {
    chips.push(`Cadenza: ogni ${r.cadence_n} mosse`);
  }
  chips.push(`□ giocati: ${s.squaresPlayed}`);
  if (s.overwritesPlayed > 0) chips.push(`Inquadrature: ${s.overwritesPlayed}`);
  if (s.clearsTriggered > 0) chips.push(`Cancellazioni: ${s.clearsTriggered}`);
  elTelemetry.innerHTML = chips.map((c) => `<span class="telemetry-chip">${c}</span>`).join("");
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
  cancelAITimer();
  if (gameState.winner !== null) return;
  if (isHumanTurn()) return;

  const delay = elPlayMode.value === "aivai" ? 420 : 260;
  aiTimer = setTimeout(() => {
    aiTimer = null;
    if (gameState.winner !== null || isHumanTurn()) return;
    const res = chooseAIMove(gameState, elAiDifficulty.value);
    if (!res) return;
    history.push(cloneState(gameState));
    hintMove = null;
    gameState = applyMove(gameState, res.move, true);
    selectedPiece = MOVE_OWN;
    renderAll();
    maybeScheduleAI();
  }, delay);
}

function undoMove() {
  cancelAITimer();
  if (history.length === 0) return;
  hintMove = null;
  if (elPlayMode.value === "ai") {
    // Pop back to human's turn
    const humanSide = Number(elHumanSide.value);
    while (history.length > 0) {
      gameState = history.pop();
      if (gameState.currentPlayer === humanSide) break;
    }
  } else {
    gameState = history.pop();
  }
  selectedPiece = MOVE_OWN;
  renderAll();
}

function showHint() {
  if (!isHumanTurn()) return;
  const res = chooseAIMove(gameState, "hard");
  if (!res) return;
  hintMove = res.move;
  selectedPiece = res.move[0];
  renderAll();
}

function populateSelectors() {
  elVariantSelect.innerHTML = "";

  const grpTop = document.createElement("optgroup");
  grpTop.label = "🏆 Top Scoperte & Consigliate";
  const grpProto = document.createElement("optgroup");
  grpProto.label = "🧪 Prototipi Iniziali & Tris Classici";
  const grpAll = document.createElement("optgroup");
  grpAll.label = "📚 Tutte le Altre Varianti Simulate";

  const featuredSet = new Set(FEATURED_IDS.map((f) => f.id));
  for (const f of FEATURED_IDS) {
    const v = catalogById.get(f.id);
    if (!v) continue;
    const rep = reportById.get(f.id);
    const opt = document.createElement("option");
    opt.value = v.id;
    const sc = rep ? ` [${rep.overall_score.toFixed(1)}]` : "";
    opt.textContent = `${v.name}${sc}`;
    if (v.category === "user_prototype" || v.category === "baseline") grpProto.appendChild(opt);
    else grpTop.appendChild(opt);
  }

  for (const rep of simData.screening_reports) {
    if (featuredSet.has(rep.variant_id)) continue;
    const v = catalogById.get(rep.variant_id);
    if (!v) continue;
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = `${v.name} [${rep.overall_score.toFixed(1)}]`;
    if (v.category === "user_prototype" || v.category === "baseline") grpProto.appendChild(opt);
    else grpAll.appendChild(opt);
  }

  elVariantSelect.appendChild(grpTop);
  elVariantSelect.appendChild(grpProto);
  elVariantSelect.appendChild(grpAll);
  elVariantSelect.value = DEFAULT_VARIANT_ID;

  // Quick preset chips
  elQuickChips.innerHTML = "";
  for (const f of FEATURED_IDS.slice(0, 6)) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip-btn";
    btn.dataset.id = f.id;
    btn.textContent = f.short;
    btn.addEventListener("click", () => {
      elVariantSelect.value = f.id;
      selectVariantById(f.id);
    });
    elQuickChips.appendChild(btn);
  }
}

function selectVariantById(id) {
  const rules = catalogById.get(id);
  if (!rules) return;
  elVariantSelect.value = id;
  startNewGame(rules);
}

function renderResearchTable() {
  const tbody = document.getElementById("variants-tbody");
  const gridFilter = document.getElementById("filter-grid").value;
  const catFilter = document.getElementById("filter-cat").value;
  const q = document.getElementById("filter-search").value.trim().toLowerCase();

  tbody.innerHTML = "";
  simData.screening_reports.forEach((rep, idx) => {
    if (gridFilter !== "all" && String(rep.board_size) !== gridFilter) return;
    if (catFilter === "novel" && (rep.category === "baseline" || rep.category === "user_prototype")) return;
    if (catFilter === "user_prototype" && rep.category !== "user_prototype") return;
    if (catFilter === "baseline" && rep.category !== "baseline") return;
    if (q && !rep.name.toLowerCase().includes(q) && !rep.variant_id.toLowerCase().includes(q)) return;

    const s = rep.strong_stats;
    const catCls =
      rep.category === "baseline"
        ? "badge-base"
        : rep.category === "user_prototype"
          ? "badge-proto"
          : "badge-novel";
    const catTxt =
      rep.category === "baseline" ? "Classico" : rep.category === "user_prototype" ? "Prototipo" : "Nuova";

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td><strong>${rep.name}</strong><span class="badge-cat ${catCls}">${catTxt}</span></td>
      <td>${rep.board_size}×${rep.board_size} (k=${rep.win_length})</td>
      <td><strong>${rep.overall_score.toFixed(1)}</strong></td>
      <td>${(s.draw_rate * 100).toFixed(1)}%</td>
      <td>${(s.x_win_rate * 100).toFixed(0)}% / ${(s.o_win_rate * 100).toFixed(0)}%</td>
      <td>${(rep.strong_vs_tactical * 100).toFixed(1)}%</td>
      <td>${s.avg_squares.toFixed(1)} (${(s.pct_games_with_square * 100).toFixed(0)}%)</td>
      <td>${(rep.pen_and_paper_score * 100).toFixed(0)}%</td>
      <td><code>${rep.exact_verdict}</code></td>
      <td><button class="play-mini-btn" type="button">Gioca →</button></td>
    `;
    tr.querySelector(".play-mini-btn").addEventListener("click", () => {
      switchTab("play");
      selectVariantById(rep.variant_id);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    tbody.appendChild(tr);
  });
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    const active = b.dataset.tab === tabName;
    b.classList.toggle("active", active);
    b.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
}

function buildCustomRules() {
  const size = Number(document.getElementById("lab-size").value);
  const k = Math.min(size, Number(document.getElementById("lab-k").value));
  const role = document.getElementById("lab-role").value;
  const placement = document.getElementById("lab-place").value;
  const mode = role === "none" ? "none" : document.getElementById("lab-mode").value;
  const paramA = Math.max(0, Number(document.getElementById("lab-param-a").value) || 0);
  const paramB = Math.max(0, Number(document.getElementById("lab-param-b").value) || 0);
  const noWin = document.getElementById("lab-nowin").checked;
  const centerSq = document.getElementById("lab-center").checked;

  return {
    id: "custom_rule",
    name: `Custom ${size}×${size} (k=${k}) · ${role}`,
    category: "custom",
    description: "Variante personalizzata creata nel Rule Lab.",
    board_size: size,
    win_length: k,
    square_role: role,
    square_placement: placement,
    square_mode: mode,
    squares_x: mode === "personal_pool" ? paramA : 0,
    squares_o: mode === "personal_pool" ? paramB : 0,
    shared_squares: mode === "shared_pool" ? Math.max(1, paramA) : 0,
    forced_prob: mode === "die_forced" ? 1 / 3 : 0,
    cadence_n: mode === "cadence" ? Math.max(2, paramA) : 3,
    no_win_on_square_turn: noWin,
    no_square_first_move: false,
    center_starts_square: centerSq,
    max_plies: 64,
  };
}

function wireEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  elBtnOwn.addEventListener("click", () => {
    selectedPiece = MOVE_OWN;
    renderAll();
  });
  elBtnSq.addEventListener("click", () => {
    selectedPiece = MOVE_SQUARE;
    renderAll();
  });

  document.getElementById("btn-restart").addEventListener("click", () => startNewGame(currentRules));
  document.getElementById("btn-undo").addEventListener("click", undoMove);
  document.getElementById("btn-hint").addEventListener("click", showHint);

  elVariantSelect.addEventListener("change", () => selectVariantById(elVariantSelect.value));

  elPlayMode.addEventListener("change", () => {
    const mode = elPlayMode.value;
    elHumanSideWrap.style.display = mode === "ai" ? "flex" : "none";
    elAiDiffWrap.style.display = mode === "pvp" ? "none" : "flex";
    startNewGame(currentRules);
  });

  elHumanSide.addEventListener("change", () => startNewGame(currentRules));
  elAiDifficulty.addEventListener("change", () => {
    if (!isHumanTurn()) maybeScheduleAI();
  });

  document.getElementById("btn-apply-custom").addEventListener("click", () => {
    startNewGame(buildCustomRules());
  });

  document.getElementById("filter-grid").addEventListener("change", renderResearchTable);
  document.getElementById("filter-cat").addEventListener("change", renderResearchTable);
  document.getElementById("filter-search").addEventListener("input", renderResearchTable);
}

async function init() {
  wireEvents();
  const resp = await fetch("data/simulation_results.json");
  simData = await resp.json();
  for (const v of simData.variants_catalog) catalogById.set(v.id, v);
  for (const r of simData.screening_reports) reportById.set(r.variant_id, r);
  for (const m of simData.mcts_verification) mctsById.set(m.variant_id, m);

  populateSelectors();
  renderResearchTable();
  selectVariantById(DEFAULT_VARIANT_ID);
}

init().catch((err) => {
  console.error(err);
  elTurnBadge.textContent = "Errore caricamento dati (avvia con uv run tts-serve)";
});
