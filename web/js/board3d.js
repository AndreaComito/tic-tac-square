/**
 * Three.js 3D Connect-4 Board Renderer for Gravity Tic-Tac-Square variants.
 * Renders a designer perforated vertical Connect-4 frame, embossed X/O tokens,
 * neutral □ blocks & 3D boxing cages, smooth gravity drop physics, hover ghost
 * preview, AI hint highlight, and subtle drag-to-orbit camera control.
 */

import {
  EMPTY,
  MOVE_OWN,
  MOVE_SQUARE,
  PLAYER_O,
  PLAYER_X,
  SQUARE,
  gravityLandingCell,
} from "./engine.js";

const THREE_LOCAL = "../vendor/three.module.min.js";
let threePromise = null;

async function loadThree() {
  if (!threePromise) {
    threePromise = import(THREE_LOCAL);
  }
  return threePromise;
}

export class GravityBoard3D {
  constructor(container, onMoveSelected) {
    this.container = container;
    this.onMoveSelected = onMoveSelected;

    this.THREE = null;
    this.renderer = null;
    this.scene = null;
    this.camera = null;
    this.rootGroup = null;
    this.frameGroup = null;
    this.piecesGroup = null;
    this.hitGroup = null;
    this.hoverGroup = null;
    this.hintMesh = null;

    this.boardSize = 0;
    this.cellStep = 1.12;
    this.pieceMap = new Map(); // cellIdx -> { group, kind, val, boxedUnder, yCurrent, yTarget, vy, scaleCur, scaleTarget }
    this.animating = false;
    this.rafId = null;
    this.lastTime = 0;

    // Camera orbit state
    this.yaw = 0.14;
    this.pitch = 0.09;
    this.targetYaw = 0.14;
    this.targetPitch = 0.09;
    this.isDragging = false;
    this.dragMoved = false;
    this.dragStart = { x: 0, y: 0 };
    this.lastPointer = { x: 0, y: 0 };

    // Interaction context
    this.context = null;
    this.hoveredMove = null;
    this.raycaster = null;
    this.pointerNDC = null;
    this.disposed = false;
    this.ready = false;

    this._onPointerDown = this._onPointerDown.bind(this);
    this._onPointerMove = this._onPointerMove.bind(this);
    this._onPointerUp = this._onPointerUp.bind(this);
    this._onPointerLeave = this._onPointerLeave.bind(this);
    this._onResize = this._onResize.bind(this);
    this._loop = this._loop.bind(this);
  }

  async init() {
    if (this.ready) return true;
    const THREE = await loadThree();
    if (this.disposed) return false;
    this.THREE = THREE;

    const w = this.container.clientWidth || 420;
    const h = this.container.clientHeight || 420;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xf8fafc);

    this.camera = new THREE.PerspectiveCamera(34, w / h, 0.1, 100);
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(w, h);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;

    this.container.innerHTML = "";
    this.container.appendChild(this.renderer.domElement);

    // Studio lighting
    const hemi = new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 1.15);
    this.scene.add(hemi);

    const key = new THREE.DirectionalLight(0xffffff, 1.15);
    key.position.set(5.5, 8.5, 9.5);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.camera.near = 1;
    key.shadow.camera.far = 30;
    const d = 6;
    key.shadow.camera.left = -d;
    key.shadow.camera.right = d;
    key.shadow.camera.top = d;
    key.shadow.camera.bottom = -d;
    key.shadow.bias = -0.0005;
    this.scene.add(key);

    const rim = new THREE.DirectionalLight(0x93c5fd, 0.45);
    rim.position.set(-6, 4, -6);
    this.scene.add(rim);

    // Root container
    this.rootGroup = new THREE.Group();
    this.scene.add(this.rootGroup);

    this.frameGroup = new THREE.Group();
    this.piecesGroup = new THREE.Group();
    this.hitGroup = new THREE.Group();
    this.hoverGroup = new THREE.Group();
    this.rootGroup.add(this.frameGroup, this.piecesGroup, this.hitGroup, this.hoverGroup);

    this.raycaster = new THREE.Raycaster();
    this.pointerNDC = new THREE.Vector2();

    const dom = this.renderer.domElement;
    dom.style.touchAction = "none";
    dom.addEventListener("pointerdown", this._onPointerDown);
    window.addEventListener("pointermove", this._onPointerMove);
    window.addEventListener("pointerup", this._onPointerUp);
    dom.addEventListener("pointerleave", this._onPointerLeave);
    dom.addEventListener("dblclick", () => {
      this.targetYaw = 0.14;
      this.targetPitch = 0.09;
    });
    window.addEventListener("resize", this._onResize);

    this.ready = true;
    this.lastTime = performance.now();
    this.rafId = requestAnimationFrame(this._loop);
    return true;
  }

  dispose() {
    this.disposed = true;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    window.removeEventListener("pointermove", this._onPointerMove);
    window.removeEventListener("pointerup", this._onPointerUp);
    window.removeEventListener("resize", this._onResize);
    if (this.renderer) {
      this.renderer.domElement.removeEventListener("pointerdown", this._onPointerDown);
      this.renderer.domElement.removeEventListener("pointerleave", this._onPointerLeave);
      this.renderer.dispose();
    }
  }

  _onResize() {
    if (!this.ready || !this.container) return;
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (w <= 0 || h <= 0) return;
    if (this._lastW === w && this._lastH === h) return;
    this._lastW = w;
    this._lastH = h;
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  }

  _cellPos(r, c, n) {
    const x = (c - (n - 1) / 2) * this.cellStep;
    const y = ((n - 1) / 2 - r) * this.cellStep;
    return { x, y };
  }

  _buildFrame(n) {
    const THREE = this.THREE;
    this.frameGroup.clear();
    this.hitGroup.clear();
    this.boardSize = n;

    const step = this.cellStep;
    const boardW = n * step + 0.36;
    const boardH = n * step + 0.36;
    const holeR = step * 0.405;

    // Perforated front and back Connect-4 face plates
    const shape = new THREE.Shape();
    const hw = boardW / 2;
    const hh = boardH / 2;
    const rad = 0.22;
    shape.moveTo(-hw + rad, -hh);
    shape.lineTo(hw - rad, -hh);
    shape.quadraticCurveTo(hw, -hh, hw, -hh + rad);
    shape.lineTo(hw, hh - rad);
    shape.quadraticCurveTo(hw, hh, hw - rad, hh);
    shape.lineTo(-hw + rad, hh);
    shape.quadraticCurveTo(-hw, hh, -hw, hh - rad);
    shape.lineTo(-hw, -hh + rad);
    shape.quadraticCurveTo(-hw, -hh, -hw + rad, -hh);

    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        const { x, y } = this._cellPos(r, c, n);
        const hole = new THREE.Path();
        hole.absarc(x, y, holeR, 0, Math.PI * 2, true);
        shape.holes.push(hole);
      }
    }

    const plateGeom = new THREE.ExtrudeGeometry(shape, {
      depth: 0.09,
      bevelEnabled: true,
      bevelThickness: 0.025,
      bevelSize: 0.02,
      bevelSegments: 2,
      curveSegments: 24,
    });

    const frameMat = new THREE.MeshStandardMaterial({
      color: 0x334155,
      roughness: 0.34,
      metalness: 0.12,
    });

    const frontPlate = new THREE.Mesh(plateGeom, frameMat);
    frontPlate.position.z = 0.20;
    frontPlate.castShadow = true;
    frontPlate.receiveShadow = true;

    const backPlate = new THREE.Mesh(plateGeom, frameMat);
    backPlate.position.z = -0.29;
    backPlate.castShadow = true;
    backPlate.receiveShadow = true;

    this.frameGroup.add(frontPlate, backPlate);

    // Side pillars & sturdy base stand
    const pillarMat = new THREE.MeshStandardMaterial({
      color: 0x1e293b,
      roughness: 0.38,
      metalness: 0.16,
    });

    const pillarGeom = new THREE.BoxGeometry(0.22, boardH + 0.34, 0.66);
    const leftPillar = new THREE.Mesh(pillarGeom, pillarMat);
    leftPillar.position.set(-hw - 0.09, -0.1, 0);
    leftPillar.castShadow = true;
    const rightPillar = new THREE.Mesh(pillarGeom, pillarMat);
    rightPillar.position.set(hw + 0.09, -0.1, 0);
    rightPillar.castShadow = true;

    // Feet + base tray
    const baseGeom = new THREE.BoxGeometry(boardW + 0.62, 0.22, 1.35);
    const baseMesh = new THREE.Mesh(baseGeom, pillarMat);
    baseMesh.position.set(0, -hh - 0.24, 0);
    baseMesh.castShadow = true;
    baseMesh.receiveShadow = true;

    // Subtle inner column dividers (translucent glass slats)
    const slatMat = new THREE.MeshStandardMaterial({
      color: 0x334155,
      roughness: 0.45,
      transparent: true,
      opacity: 0.35,
    });
    const slatGeom = new THREE.BoxGeometry(0.04, boardH - 0.12, 0.38);
    for (let c = 1; c < n; c++) {
      const x = (c - n / 2) * step;
      const slat = new THREE.Mesh(slatGeom, slatMat);
      slat.position.set(x, 0, 0);
      this.frameGroup.add(slat);
    }

    // Soft studio shadow floor
    const floorGeom = new THREE.PlaneGeometry(18, 18);
    const floorMat = new THREE.ShadowMaterial({ opacity: 0.12 });
    const floor = new THREE.Mesh(floorGeom, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -hh - 0.36;
    floor.receiveShadow = true;

    this.frameGroup.add(leftPillar, rightPillar, baseMesh, floor);

    // Invisible raycast hitboxes per cell (for both column drop & direct piece boxing)
    const hitMat = new THREE.MeshBasicMaterial({ visible: false });
    const hitGeom = new THREE.BoxGeometry(step * 0.96, step * 0.96, 0.72);
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        const idx = r * n + c;
        const { x, y } = this._cellPos(r, c, n);
        const hit = new THREE.Mesh(hitGeom, hitMat);
        hit.position.set(x, y, 0);
        hit.userData = { cellIdx: idx, row: r, col: c };
        this.hitGroup.add(hit);
      }
    }

    // Adjust camera distance smoothly for 4x4 vs 5x5
    const dist = n === 4 ? 10.6 : 12.6;
    this.cameraDist = dist;
    this._updateCamera();
  }

  _createDiscToken(player, isGhost = false, muted = false) {
    const THREE = this.THREE;
    const g = new THREE.Group();
    const color = player === PLAYER_X ? 0xe14b32 : 0x2563eb;
    const discMat = new THREE.MeshStandardMaterial({
      color,
      roughness: 0.32,
      metalness: 0.08,
      transparent: isGhost || muted,
      opacity: isGhost ? 0.55 : muted ? 0.45 : 1.0,
    });
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.43, 0.43, 0.28, 32), discMat);
    disc.rotation.x = Math.PI / 2;
    disc.castShadow = !isGhost;
    disc.receiveShadow = !isGhost;
    g.add(disc);

    // Raised crisp white symbol on front and back faces
    const symMat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      roughness: 0.25,
      transparent: isGhost || muted,
      opacity: isGhost ? 0.75 : muted ? 0.55 : 0.96,
    });

    for (const zSign of [1, -1]) {
      const zOff = zSign * 0.15;
      if (player === PLAYER_X) {
        const barGeom = new THREE.BoxGeometry(0.42, 0.095, 0.035);
        const b1 = new THREE.Mesh(barGeom, symMat);
        b1.rotation.z = Math.PI / 4;
        b1.position.z = zOff;
        const b2 = new THREE.Mesh(barGeom, symMat);
        b2.rotation.z = -Math.PI / 4;
        b2.position.z = zOff;
        g.add(b1, b2);
      } else {
        const ring = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.048, 12, 28), symMat);
        ring.position.z = zOff;
        g.add(ring);
      }
    }
    return g;
  }

  _createSquareToken(isWall, boxedUnder = EMPTY, isGhost = false) {
    const THREE = this.THREE;
    const g = new THREE.Group();

    if (boxedUnder === PLAYER_X || boxedUnder === PLAYER_O) {
      // Show the boxed enemy disc softly inside a crisp 3D square cage!
      const inner = this._createDiscToken(boxedUnder, false, true);
      inner.scale.setScalar(0.76);
      g.add(inner);

      const cageMat = new THREE.MeshStandardMaterial({
        color: 0x1e293b,
        roughness: 0.3,
        metalness: 0.25,
      });
      const goldMat = new THREE.MeshStandardMaterial({
        color: 0xf59e0b,
        roughness: 0.28,
        metalness: 0.35,
      });

      const s = 0.76;
      const t = 0.085;
      const d = 0.34;
      const hBar = new THREE.BoxGeometry(s + t, t, d);
      const vBar = new THREE.BoxGeometry(t, s + t, d);

      const top = new THREE.Mesh(hBar, cageMat); top.position.y = s / 2;
      const bot = new THREE.Mesh(hBar, cageMat); bot.position.y = -s / 2;
      const lft = new THREE.Mesh(vBar, cageMat); lft.position.x = -s / 2;
      const rgt = new THREE.Mesh(vBar, cageMat); rgt.position.x = s / 2;
      g.add(top, bot, lft, rgt);

      // Golden front/back highlight trim
      const trimH = new THREE.BoxGeometry(s + t * 0.6, 0.03, 0.37);
      const trimV = new THREE.BoxGeometry(0.03, s + t * 0.6, 0.37);
      const th1 = new THREE.Mesh(trimH, goldMat); th1.position.y = s / 2;
      const th2 = new THREE.Mesh(trimH, goldMat); th2.position.y = -s / 2;
      const tv1 = new THREE.Mesh(trimV, goldMat); tv1.position.x = -s / 2;
      const tv2 = new THREE.Mesh(trimV, goldMat); tv2.position.x = s / 2;
      g.add(th1, th2, tv1, tv2);
      return g;
    }

    // Standalone neutral □ block
    const bodyMat = new THREE.MeshStandardMaterial({
      color: isWall ? 0x334155 : 0xfef3c7,
      roughness: 0.35,
      metalness: 0.1,
      transparent: isGhost,
      opacity: isGhost ? 0.58 : 1.0,
    });
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.76, 0.28), bodyMat);
    body.castShadow = !isGhost;
    body.receiveShadow = !isGhost;
    g.add(body);

    // Crisp outer dark border frame on both faces
    const borderMat = new THREE.MeshStandardMaterial({
      color: isWall ? 0x0f172a : 0x1e293b,
      roughness: 0.32,
      metalness: 0.2,
      transparent: isGhost,
      opacity: isGhost ? 0.7 : 1.0,
    });
    const s = 0.66;
    const t = 0.08;
    const hGeom = new THREE.BoxGeometry(s + t, t, 0.33);
    const vGeom = new THREE.BoxGeometry(t, s + t, 0.33);
    const top = new THREE.Mesh(hGeom, borderMat); top.position.y = s / 2;
    const bot = new THREE.Mesh(hGeom, borderMat); bot.position.y = -s / 2;
    const lft = new THREE.Mesh(vGeom, borderMat); lft.position.x = -s / 2;
    const rgt = new THREE.Mesh(vGeom, borderMat); rgt.position.x = s / 2;
    g.add(top, bot, lft, rgt);

    // Inner amber square accent (wildcard)
    if (!isWall) {
      const accentMat = new THREE.MeshStandardMaterial({
        color: 0xd97706,
        roughness: 0.3,
        metalness: 0.25,
        transparent: isGhost,
        opacity: isGhost ? 0.65 : 1.0,
      });
      const innerSq = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.30, 0.32), accentMat);
      g.add(innerSq);
    }
    return g;
  }

  syncState(ctx) {
    if (!this.ready) return;
    this.context = ctx;
    const { state } = ctx;
    const n = state.rules.board_size;
    if (this.boardSize !== n) {
      this._buildFrame(n);
      this.pieceMap.clear();
      this.piecesGroup.clear();
    }

    const isWall = state.rules.square_role === "wall" || state.rules.square_role === "line_clear";
    const winSet = new Set(state.winningLine || []);
    const topDropY = ((n - 1) / 2) * this.cellStep + 1.55;

    // Remove pieces that no longer exist (undo / restart / clear)
    for (const [idx, entry] of this.pieceMap.entries()) {
      const curVal = state.board[idx];
      const curUnder = state.boxedUnder[idx];
      if (curVal === EMPTY || curVal !== entry.val || curUnder !== entry.boxedUnder) {
        this.piecesGroup.remove(entry.group);
        this.pieceMap.delete(idx);
      }
    }

    // Add newly placed or newly boxed pieces
    for (let idx = 0; idx < n * n; idx++) {
      const v = state.board[idx];
      if (v === EMPTY) continue;
      const under = state.boxedUnder[idx];
      const r = Math.floor(idx / n);
      const c = idx % n;
      const { x, y } = this._cellPos(r, c, n);

      if (!this.pieceMap.has(idx)) {
        const group =
          v === SQUARE
            ? this._createSquareToken(isWall, under, false)
            : this._createDiscToken(v, false, false);

        const isOverwriteBox = v === SQUARE && (under === PLAYER_X || under === PLAYER_O);
        const startY = isOverwriteBox ? y : topDropY;
        const startScale = isOverwriteBox ? 1.32 : 1.0;

        group.position.set(x, startY, 0);
        group.scale.setScalar(startScale);
        this.piecesGroup.add(group);
        this.pieceMap.set(idx, {
          group,
          val: v,
          boxedUnder: under,
          yCurrent: startY,
          yTarget: y,
          vy: 0,
          scaleCur: startScale,
          scaleTarget: 1.0,
          isWin: winSet.has(idx),
        });
      } else {
        this.pieceMap.get(idx).isWin = winSet.has(idx);
      }
    }

    // Hint indicator
    this._syncHint(ctx.hintMove, n);
    // Clear hover if turn changed or game ended
    this._updateHoverVisual(null);
  }

  _syncHint(hintMove, n) {
    const THREE = this.THREE;
    if (this.hintMesh) {
      this.rootGroup.remove(this.hintMesh);
      this.hintMesh = null;
    }
    if (!hintMove) return;
    const [, idx] = hintMove;
    const r = Math.floor(idx / n);
    const c = idx % n;
    const { x, y } = this._cellPos(r, c, n);
    const ringMat = new THREE.MeshBasicMaterial({ color: 0xf59e0b, side: THREE.DoubleSide });
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.41, 0.50, 32), ringMat);
    ring.position.set(x, y, 0.34);
    this.hintMesh = ring;
    this.rootGroup.add(ring);
  }

  _resolveHitMove(hitData) {
    if (!this.context || !this.context.humanCanAct) return null;
    const { state, selectedPiece, ownMoves, sqMoves } = this.context;
    const n = state.rules.board_size;
    const { cellIdx, col } = hitData;
    const v = state.board[cellIdx];
    const landing = gravityLandingCell(state.board, n, col);

    if (selectedPiece === MOVE_OWN) {
      if (v === EMPTY && landing !== -1 && ownMoves.has(landing)) {
        return { move: [MOVE_OWN, landing], isBox: false, col };
      }
      if ((v === PLAYER_X || v === PLAYER_O) && sqMoves.has(cellIdx)) {
        return { move: [MOVE_SQUARE, cellIdx], isBox: true, col };
      }
      if (landing !== -1 && ownMoves.has(landing)) {
        return { move: [MOVE_OWN, landing], isBox: false, col };
      }
    } else {
      if (sqMoves.has(cellIdx)) {
        return { move: [MOVE_SQUARE, cellIdx], isBox: v !== EMPTY, col };
      }
      if (landing !== -1 && sqMoves.has(landing)) {
        return { move: [MOVE_SQUARE, landing], isBox: false, col };
      }
    }
    return null;
  }

  _updateHoverVisual(resolved) {
    const THREE = this.THREE;
    this.hoverGroup.clear();
    this.hoveredMove = resolved;
    if (!resolved || !this.context) {
      if (this.renderer) this.renderer.domElement.style.cursor = this.isDragging ? "grabbing" : "grab";
      return;
    }
    this.renderer.domElement.style.cursor = "pointer";

    const { state } = this.context;
    const n = state.rules.board_size;
    const [kind, targetIdx] = resolved.move;
    const r = Math.floor(targetIdx / n);
    const c = targetIdx % n;
    const { x, y } = this._cellPos(r, c, n);

    if (resolved.isBox) {
      // Golden 3D wireframe box preview directly around the target enemy piece
      const edges = new THREE.EdgesGeometry(new THREE.BoxGeometry(0.88, 0.88, 0.44));
      const line = new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: 0xf59e0b }));
      line.position.set(x, y, 0);
      this.hoverGroup.add(line);
    } else {
      // Floating translucent ghost token above the column + soft landing ring
      const isWall = state.rules.square_role === "wall" || state.rules.square_role === "line_clear";
      const ghost =
        kind === MOVE_SQUARE
          ? this._createSquareToken(isWall, EMPTY, true)
          : this._createDiscToken(state.currentPlayer, true, false);
      const hoverY = ((n - 1) / 2) * this.cellStep + 1.05;
      ghost.position.set(x, hoverY, 0);
      ghost.userData.baseY = hoverY;
      ghost.userData.isGhost = true;
      this.hoverGroup.add(ghost);

      const ringColor = kind === MOVE_SQUARE ? 0xd97706 : state.currentPlayer === PLAYER_X ? 0xe14b32 : 0x2563eb;
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(0.36, 0.44, 28),
        new THREE.MeshBasicMaterial({ color: ringColor, transparent: true, opacity: 0.55, side: THREE.DoubleSide })
      );
      ring.position.set(x, y, 0.33);
      this.hoverGroup.add(ring);
    }
  }

  _raycastFromEvent(e) {
    if (!this.ready || !this.renderer) return null;
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNDC, this.camera);
    const hits = this.raycaster.intersectObjects(this.hitGroup.children, false);
    if (hits.length === 0) return null;
    return this._resolveHitMove(hits[0].object.userData);
  }

  _onPointerDown(e) {
    this.isDragging = true;
    this.dragMoved = false;
    this.dragStart = { x: e.clientX, y: e.clientY };
    this.lastPointer = { x: e.clientX, y: e.clientY };
  }

  _onPointerMove(e) {
    if (!this.ready) return;
    if (this.isDragging) {
      const dx = e.clientX - this.lastPointer.x;
      const dy = e.clientY - this.lastPointer.y;
      if (Math.hypot(e.clientX - this.dragStart.x, e.clientY - this.dragStart.y) > 6) {
        this.dragMoved = true;
      }
      if (this.dragMoved) {
        this.targetYaw = Math.max(-0.62, Math.min(0.62, this.targetYaw - dx * 0.006));
        this.targetPitch = Math.max(-0.22, Math.min(0.36, this.targetPitch + dy * 0.005));
      }
      this.lastPointer = { x: e.clientX, y: e.clientY };
      return;
    }

    const rect = this.renderer.domElement.getBoundingClientRect();
    if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) {
      return;
    }
    const resolved = this._raycastFromEvent(e);
    this._updateHoverVisual(resolved);
  }

  _onPointerUp(e) {
    if (!this.isDragging) return;
    const wasDrag = this.dragMoved;
    this.isDragging = false;
    this.dragMoved = false;
    if (!wasDrag) {
      const resolved = this._raycastFromEvent(e);
      if (resolved && this.onMoveSelected) {
        this.onMoveSelected(resolved.move);
      }
    }
  }

  _onPointerLeave() {
    if (!this.isDragging) this._updateHoverVisual(null);
  }

  _updateCamera() {
    if (!this.camera) return;
    const dist = this.cameraDist || 12.2;
    const cx = Math.sin(this.yaw) * Math.cos(this.pitch) * dist;
    const cy = Math.sin(this.pitch) * dist + 0.12;
    const cz = Math.cos(this.yaw) * Math.cos(this.pitch) * dist;
    this.camera.position.set(cx, cy, cz);
    this.camera.lookAt(0, 0.05, 0);
  }

  _loop(now) {
    if (this.disposed) return;
    const dt = Math.min(0.05, (now - this.lastTime) / 1000);
    this.lastTime = now;

    // Smooth camera orbit damping
    this.yaw += (this.targetYaw - this.yaw) * Math.min(1, dt * 10);
    this.pitch += (this.targetPitch - this.pitch) * Math.min(1, dt * 10);
    this._updateCamera();

    // Piece gravity drop & boxing spring physics
    const gravityAccel = 34.0;
    for (const entry of this.pieceMap.values()) {
      if (entry.yCurrent > entry.yTarget || Math.abs(entry.vy) > 0.01) {
        entry.vy -= gravityAccel * dt;
        entry.yCurrent += entry.vy * dt;
        if (entry.yCurrent <= entry.yTarget) {
          entry.yCurrent = entry.yTarget;
          if (Math.abs(entry.vy) > 1.8) {
            entry.vy = -entry.vy * 0.22; // Crisp little Forza-4 bounce!
          } else {
            entry.vy = 0;
          }
        }
        entry.group.position.y = entry.yCurrent;
      }

      if (Math.abs(entry.scaleCur - entry.scaleTarget) > 0.002) {
        entry.scaleCur += (entry.scaleTarget - entry.scaleCur) * Math.min(1, dt * 14);
        entry.group.scale.setScalar(entry.scaleCur);
      }

      // Gentle golden pulse on winning pieces
      if (entry.isWin) {
        const pulse = 1.0 + 0.06 * Math.sin(now * 0.007);
        entry.group.scale.setScalar(pulse);
      }
    }

    // Hover ghost bobbing
    for (const ch of this.hoverGroup.children) {
      if (ch.userData.isGhost) {
        ch.position.y = ch.userData.baseY + Math.sin(now * 0.005) * 0.07;
      }
    }

    // Hint ring pulse
    if (this.hintMesh) {
      const s = 1.0 + 0.08 * Math.sin(now * 0.008);
      this.hintMesh.scale.setScalar(s);
    }

    this.renderer.render(this.scene, this.camera);
    this.rafId = requestAnimationFrame(this._loop);
  }
}
