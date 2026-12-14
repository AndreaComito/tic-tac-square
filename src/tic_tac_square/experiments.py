"""Multi-stage computational experiment runner, chart generator, and report builder."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import json
import os
from pathlib import Path
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from tic_tac_square.metrics import (
    VariantReport,
    evaluate_variant_mcts_deep,
    evaluate_variant_screening,
)
from tic_tac_square.rl import train_selfplay_rl
from tic_tac_square.rules import GameRules, build_variant_catalog, get_variant_map


def _screen_worker(args: tuple[GameRules, int]) -> VariantReport:
    rules, seed = args
    return evaluate_variant_screening(rules, seed=seed)


def _mcts_worker(args: tuple[GameRules, int]) -> dict:
    rules, seed = args
    return evaluate_variant_mcts_deep(rules, seed=seed)


def _rl_worker(args: tuple[GameRules, int, int]) -> dict:
    rules, episodes, seed = args
    _, summary = train_selfplay_rl(rules, episodes=episodes, seed=seed, eval_every=100)
    return asdict(summary)


def generate_charts(
    reports: list[VariantReport],
    mcts_results: list[dict],
    rl_results: list[dict],
    charts_dir: Path,
) -> None:
    """Create crisp publication-style matplotlib figures summarizing our discoveries."""
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "axes.edgecolor": "#E2E8F0",
            "axes.grid": True,
            "grid.color": "#EEF2F6",
            "grid.linestyle": "--",
            "grid.alpha": 0.9,
            "text.color": "#0F172A",
            "axes.labelcolor": "#334155",
            "xtick.color": "#475569",
            "ytick.color": "#475569",
            "font.size": 10,
        }
    )

    # 1. Top 15 vs Baselines & User Prototypes (Horizontal Bar Chart)
    ranked = sorted(reports, key=lambda r: r.overall_score, reverse=True)
    top_ids = {r.variant_id for r in ranked[:12]}
    highlight_ids = {
        "classic_3x3",
        "classic_4x4_k3",
        "classic_4x4_k4",
        "proto_3x3_d6_wild",
        "proto_4x4k3_d6_wall",
        "proto_4x4k3_eraser",
        "proto_3x3_p3_over_wall",
    }
    subset = [r for r in ranked if r.variant_id in (top_ids | highlight_ids)]
    subset.sort(key=lambda r: r.overall_score)

    fig, ax = plt.subplots(figsize=(11, 7.5))
    colors = []
    for r in subset:
        if r.category == "baseline":
            colors.append("#94A3B8")
        elif r.category == "user_prototype":
            colors.append("#E14B32")
        else:
            colors.append("#2563EB")

    labels = [r.name for r in subset]
    vals = [r.overall_score for r in subset]
    bars = ax.barh(labels, vals, color=colors, edgecolor="#0F172A", linewidth=0.5)
    for bar, v in zip(bars, vals):
        ax.text(v + 0.8, bar.get_y() + bar.get_height() / 2, f"{v:.1f}", va="center", fontsize=8.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Indice Ludometrico Complessivo (0–100)")
    ax.set_title("Tic-Tac-Square: Migliori Varianti Scoperte vs Baseline e Prototipi Iniziali", fontweight="bold")
    from matplotlib.patches import Patch
    ax.legend(
        handles=[
            Patch(facecolor="#2563EB", label="Nuove varianti esplorate"),
            Patch(facecolor="#E14B32", label="Prototipi iniziali (dado / gomma / 3×3)"),
            Patch(facecolor="#94A3B8", label="Baseline Tris classico"),
        ],
        loc="lower right",
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
    )
    plt.tight_layout()
    plt.savefig(charts_dir / "ranking_overview.png", dpi=160, facecolor="#FFFFFF")
    plt.close(fig)

    # 2. Design Space Map: Draw Rate vs Balance (color = Skill Score, marker = category)
    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    draw_rates = [r.strong_stats["draw_rate"] * 100 for r in reports]
    x_bias = [abs(r.strong_stats["x_win_rate"] - r.strong_stats["o_win_rate"]) * 100 for r in reports]
    skills = [r.skill_score * 100 for r in reports]

    sc = ax.scatter(
        draw_rates,
        x_bias,
        c=skills,
        cmap="viridis",
        s=[95 if r.variant_id in top_ids else 55 for r in reports],
        alpha=0.88,
        edgecolors="#222",
        linewidth=0.7,
    )
    # Sweet spot box: low draw (<25%) AND low bias (<25%)
    ax.axvspan(0, 25, ymin=0, ymax=0.28, color="#2F855A", alpha=0.10)
    ax.text(2, 22, "ZONA IDEALE\n(pochi pareggi + equilibrio)", color="#22543D", fontsize=8, fontweight="bold")

    # Annotate top 5 + classic_3x3 + key prototypes
    annotate_ids = {r.variant_id for r in ranked[:5]} | {"classic_3x3", "classic_4x4_k3", "classic_4x4_k4", "proto_3x3_d6_wild"}
    for r in reports:
        if r.variant_id in annotate_ids:
            ax.annotate(
                r.variant_id,
                (r.strong_stats["draw_rate"] * 100, abs(r.strong_stats["x_win_rate"] - r.strong_stats["o_win_rate"]) * 100),
                xytext=(5, 4),
                textcoords="offset points",
                fontsize=7.5,
                fontweight="bold" if r.variant_id in {x.variant_id for x in ranked[:5]} else "normal",
            )
    cbar = plt.colorbar(sc, ax=ax)
    cbar.set_label("Skill Expressiveness (0–100)")
    ax.set_xlabel("Tasso di Pareggio Strong vs Strong (%) — più basso è meglio")
    ax.set_ylabel("Squilibrio |Vittorie X - Vittorie O| (%) — più basso è meglio")
    ax.set_title(f"Mappa dello Spazio di Design ({len(reports)} Varianti): Pareggi vs Bilanciamento vs Abilità", fontweight="bold")
    ax.set_xlim(-3, 105)
    ax.set_ylim(-3, 105)
    plt.tight_layout()
    plt.savefig(charts_dir / "design_space_map.png", dpi=160, facecolor="#FFFFFF")
    plt.close(fig)

    # 3. MCTS Verification Bar Chart (X win / Draw / O win stacked bars for finalists + prototypes)
    if mcts_results:
        fig, ax = plt.subplots(figsize=(10.5, 5.8))
        names = [m["name"] for m in mcts_results]
        x_w = [m["mcts_selfplay"]["x_win_rate"] * 100 for m in mcts_results]
        dr = [m["mcts_selfplay"]["draw_rate"] * 100 for m in mcts_results]
        o_w = [m["mcts_selfplay"]["o_win_rate"] * 100 for m in mcts_results]
        y = np.arange(len(names))

        ax.barh(y, x_w, color="#E14B32", alpha=0.9, label="Vittorie X (%)")
        ax.barh(y, dr, left=x_w, color="#CBD5E1", alpha=0.95, label="Pareggi (%)")
        ax.barh(y, o_w, left=np.array(x_w) + np.array(dr), color="#2563EB", alpha=0.9, label="Vittorie O (%)")
        ax.axvline(50, color="#0F172A", linestyle=":", linewidth=1.2)
        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=8.5)
        ax.invert_yaxis()
        ax.set_xlabel("Distribuzione Esiti MCTS vs MCTS (%)")
        ax.set_title("Verifica MCTS-UCT: Bilanciamento ed Eliminazione del Pareggio", fontweight="bold", fontsize=11)
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.18), ncol=3, facecolor="#FFFFFF", edgecolor="#E2E8F0")
        plt.tight_layout()
        plt.savefig(charts_dir / "mcts_verification.png", dpi=160, bbox_inches="tight", facecolor="#FFFFFF")
        plt.close(fig)

    # 4. RL Self-Play Learning Curves
    if rl_results:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8))
        cmap = plt.get_cmap("tab10")
        for idx, rl in enumerate(rl_results):
            eps = [c["episode"] for c in rl["eval_checkpoints"]]
            vs_r = [c["vs_random"] * 100 for c in rl["eval_checkpoints"]]
            vs_t = [c["vs_tactical"] * 100 for c in rl["eval_checkpoints"]]
            col = cmap(idx % 10)
            ax1.plot(eps, vs_r, marker="o", linewidth=2, color=col, label=rl["variant_id"])
            ax2.plot(eps, vs_t, marker="s", linewidth=2, color=col, label=rl["variant_id"])

        ax1.set_title("RL Self-Play vs Random (%)", fontweight="bold")
        ax1.set_xlabel("Episodi di Self-Play")
        ax1.set_ylabel("Punteggio (%)")
        ax1.set_ylim(40, 103)

        ax2.set_title("RL Self-Play vs Agente Tattico (%)", fontweight="bold")
        ax2.set_xlabel("Episodi di Self-Play")
        ax2.set_ylabel("Punteggio (%)")
        ax2.set_ylim(20, 100)
        ax2.legend(fontsize=7.5, loc="lower right", facecolor="#FFFFFF", edgecolor="#E2E8F0")
        plt.suptitle("Apprendimento per Rinforzo (Rete Neurale Value + D4 Augmentation)", fontweight="bold")
        plt.tight_layout()
        plt.savefig(charts_dir / "rl_learning_curves.png", dpi=160, facecolor="#FFFFFF")
        plt.close(fig)


def write_markdown_report(
    reports: list[VariantReport],
    mcts_results: list[dict],
    rl_results: list[dict],
    output_path: Path,
) -> None:
    """Write a clear, data-backed Italian Markdown report in results/REPORT.md."""
    ranked = sorted(reports, key=lambda r: r.overall_score, reverse=True)
    mcts_by_id = {m["variant_id"]: m for m in mcts_results}
    rl_by_id = {r["variant_id"]: r for r in rl_results}
    vmap = get_variant_map()

    lines: list[str] = [
        "# Tic-Tac-Square — Report di Computational Game Design",
        "",
        f"Sono state simulate e valutate sistematicamente **{len(reports)} varianti** di Tris con pedina neutra `□`,",
        "combinando **solver esatti** (Negamax Alpha-Beta & Expectiminimax con simmetria diedrale $D_4$),",
        "**tornei multi-skill** (Random, Tattico 1-ply, Alpha-Beta, MCTS-UCT) e **Reinforcement Learning via self-play**",
        "(rete neurale MLP value-function in NumPy con TD($\\lambda$) e data augmentation $D_4$).",
        "",
        "## 1. Verdetti del Solver Esatto (Griglia 3×3)",
        "",
        "| Variante | Verdetto Esatto | Valore X | Pareggi Strong | Note |",
        "|---|---|---:|---:|---|",
    ]
    for r in reports:
        if r.board_size == 3:
            val_s = f"{r.exact_value_x:+.3f}" if r.exact_value_x is not None else "—"
            lines.append(
                f"| `{r.variant_id}` ({r.name}) | **{r.exact_verdict}** | {val_s} | {r.strong_stats['draw_rate']*100:.1f}% | {vmap[r.variant_id].description} |"
            )

    lines += [
        "",
        "## 2. Classifica Finale: Top 12 Varianti Scoperte",
        "",
        "| # | ID | Variante | Score | Pareggi (Strong) | X / O (Strong) | Skill (AB vs Tact) | Uso □ | Mosse medie | Carta&Penna |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for idx, r in enumerate(ranked[:12], 1):
        st = r.strong_stats
        lines.append(
            f"| {idx} | `{r.variant_id}` | {r.name} | **{r.overall_score:.1f}** | "
            f"{st['draw_rate']*100:.1f}% | {st['x_win_rate']*100:.0f}% / {st['o_win_rate']*100:.0f}% | "
            f"{r.strong_vs_tactical*100:.1f}% | {st['avg_squares']:.1f} ({st['pct_games_with_square']*100:.0f}%) | "
            f"{st['avg_plies']:.1f} | {r.pen_and_paper_score*100:.0f}% |"
        )

    lines += [
        "",
        "## 3. Confronto Quantitativo con Baseline e Prototipi Precedenti",
        "",
        "| Categoria | ID | Variante | Score | Pareggi (Strong) | X / O | Skill (AB vs Tact) | Uso □ | Mosse |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in reports:
        if r.category in ("baseline", "user_prototype"):
            st = r.strong_stats
            lines.append(
                f"| {r.category} | `{r.variant_id}` | {r.name} | **{r.overall_score:.1f}** | "
                f"{st['draw_rate']*100:.1f}% | {st['x_win_rate']*100:.0f}% / {st['o_win_rate']*100:.0f}% | "
                f"{r.strong_vs_tactical*100:.1f}% | {st['avg_squares']:.1f} ({st['pct_games_with_square']*100:.0f}%) | "
                f"{st['avg_plies']:.1f} |"
            )

    lines += [
        "",
        "## 4. Verifica Profonda con MCTS-UCT (Finaliste + Prototipi)",
        "",
        "| Variante | MCTS X% | MCTS Pareggio% | MCTS O% | MCTS vs Tattico | Cambio Fronte | □ medi | Mosse |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in mcts_results:
        sp = m["mcts_selfplay"]
        lines.append(
            f"| `{m['variant_id']}` ({m['name']}) | {sp['x_win_rate']*100:.1f}% | {sp['draw_rate']*100:.1f}% | "
            f"{sp['o_win_rate']*100:.1f}% | {m['mcts_vs_tactical']*100:.1f}% | {sp['lead_change_rate']*100:.1f}% | "
            f"{sp['avg_squares']:.1f} | {sp['avg_plies']:.1f} |"
        )

    lines += [
        "",
        "## 5. Esperimenti di Reinforcement Learning (Self-Play Neural ValueNet)",
        "",
        "| Variante | Episodi | RL vs Random | RL vs Tattico | Self-Play X / Draw / O | □ medi | Timing □ (Inizio/Metà/Fine) |",
        "|---|---:|---:|---:|---|---:|---|",
    ]
    for rl in rl_results:
        t = rl["square_timing_early_mid_late"]
        lines.append(
            f"| `{rl['variant_id']}` | {rl['episodes']} | {rl['final_vs_random_score']*100:.1f}% | "
            f"{rl['final_vs_tactical_score']*100:.1f}% | "
            f"{rl['selfplay_x_win_rate']*100:.0f}% / {rl['selfplay_draw_rate']*100:.0f}% / {rl['selfplay_o_win_rate']*100:.0f}% | "
            f"{rl['selfplay_avg_squares']:.1f} | {t[0]*100:.0f}% / {t[1]*100:.0f}% / {t[2]*100:.0f}% |"
        )

    lines += [
        "",
        "## 6. Grafici Generati",
        "- `results/charts/ranking_overview.png`",
        "- `results/charts/design_space_map.png`",
        "- `results/charts/mcts_verification.png`",
        "- `results/charts/rl_learning_curves.png`",
        "",
    ]

    output_path.write_text("\n".join(lines), encoding="utf-8")


def run_all_experiments(output_dir: Path | None = None) -> dict:
    """Execute the full 3-stage pipeline and save results, charts, and report."""
    t0 = time.perf_counter()
    root = output_dir or Path("results")
    root.mkdir(parents=True, exist_ok=True)
    charts_dir = root / "charts"

    catalog = build_variant_catalog()
    vmap = get_variant_map()
    workers = max(1, min(8, (os.cpu_count() or 4)))

    print(f"[Stage 1 & 2] Screening {len(catalog)} variants on {workers} CPU workers...")
    reports: list[VariantReport] = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_screen_worker, (v, 1000 + i * 37)): v.id for i, v in enumerate(catalog)}
        for fut in as_completed(futs):
            rep = fut.result()
            reports.append(rep)
    reports.sort(key=lambda r: r.overall_score, reverse=True)
    t1 = time.perf_counter()
    print(f"  Completed screening in {t1 - t0:.1f}s. Top 5:")
    for r in reports[:5]:
        print(
            f"   - {r.variant_id:34s} score={r.overall_score:5.1f} "
            f"draw={r.strong_stats['draw_rate']*100:4.1f}% "
            f"X/O={r.strong_stats['x_win_rate']*100:4.0f}/{r.strong_stats['o_win_rate']*100:4.0f}% "
            f"skill={r.strong_vs_tactical*100:4.1f}% exact={r.exact_verdict}"
        )

    # Select top 12 symmetric novel variants + 4 reference/prototypes for deep MCTS verification
    top_novel = [
        r.variant_id
        for r in reports
        if r.category not in ("baseline", "user_prototype") and r.is_symmetric_agency
    ][:12]
    ref_ids = [
        "classic_3x3",
        "r3_grav_5x5k4_classic",
        "proto_4x4k4_d6_wild",
        "proto_4x4k3_d6_wall",
    ]
    mcts_ids = list(dict.fromkeys(top_novel + ref_ids))

    print(f"\n[Stage 3a] Deep MCTS-UCT verification on {len(mcts_ids)} variants...")
    mcts_results_map: dict[str, dict] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_mcts_worker, (vmap[vid], 5000 + i * 71)): vid for i, vid in enumerate(mcts_ids)}
        for fut in as_completed(futs):
            res = fut.result()
            mcts_results_map[res["variant_id"]] = res
    mcts_results = [mcts_results_map[vid] for vid in mcts_ids]
    t2 = time.perf_counter()
    print(f"  Completed MCTS verification in {t2 - t1:.1f}s.")

    # Stage 3b: RL Self-Play on top 5 finalists + classic 3x3 + 1 user prototype
    rl_ids = list(dict.fromkeys(top_novel[:5] + ["classic_3x3", "proto_4x4k3_d6_wall"]))
    print(f"\n[Stage 3b] Neural Self-Play RL (400 episodes each) on {len(rl_ids)} variants...")
    rl_results_map: dict[str, dict] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_rl_worker, (vmap[vid], 400, 9000 + i * 29)): vid for i, vid in enumerate(rl_ids)}
        for fut in as_completed(futs):
            res = fut.result()
            rl_results_map[res["variant_id"]] = res
    rl_results = [rl_results_map[vid] for vid in rl_ids]
    t3 = time.perf_counter()
    print(f"  Completed RL self-play in {t3 - t2:.1f}s (total {t3 - t0:.1f}s).")

    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_variants": len(reports),
        "runtime_seconds": round(t3 - t0, 2),
        "variants_catalog": [v.to_dict() for v in catalog],
        "screening_reports": [r.to_dict() for r in reports],
        "mcts_verification": mcts_results,
        "rl_selfplay": rl_results,
    }
    (root / "simulation_results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    generate_charts(reports, mcts_results, rl_results, charts_dir)
    write_markdown_report(reports, mcts_results, rl_results, root / "REPORT.md")
    print(f"\nSaved results to {root / 'simulation_results.json'}, charts to {charts_dir}, and {root / 'REPORT.md'}.")
    return payload


def main() -> None:
    run_all_experiments()


if __name__ == "__main__":
    main()
