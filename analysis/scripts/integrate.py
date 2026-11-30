"""Integrate lane C (KV260 transfer, GA, board) and part A results with the offline analysis.

Usage: python3 integrate.py <laneC dir> <partA kv260_all_results.csv> <results dir> <figures dir>
Latency on KV260 = worst-case cycles x 10 ns (Vitis 2022.2 reports the best case in ClockInfo.Latency
for variable-trip loops; the 2021.1 dataset values correspond to the worst case).
"""
import sys, warnings
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")

C, A_CSV, RES, FIG = sys.argv[1:5]
NAMES = {"machsuite-md-knn": "MD KNN", "machsuite-spmv-ellpack": "SPMV", "machsuite-stencil2d": "Stencil2D",
         "machsuite-stencil3d": "Stencil3D", "rodinia-knn-0-baseline": "KNN (B)", "rodinia-knn-1-tiling": "KNN (T)"}
CAP = {"DSP": 1728 / 1248, "FF": 460800 / 234240, "LUT": 230400 / 117120}   # ZCU104 / KV260 capacity
out = []
def say(s=""):
    out.append(s); print(s)

t = pd.read_csv(f"{C}/transfer/transfer_designs_full.csv")
t = t[t.app.isin(NAMES)]   # final kernels only; Pathfinder (B) transfer still running in the 22 Nov snapshot
t["kv_worst_ms"] = t.kv_worst_cycles * 10 / 1e6
t["ratio"] = t.kv_worst_ms / t.ds_latency_ms
ok = t[(t.status == "done") & (t.exit_code == 0) & t.kv_worst_ms.notna()]
P = pd.read_csv(f"{RES}/pareto.csv")
P = P[(P.device == "ZCU104") & (P.clock_ns == 10) & P.app.isin(t.app)]
paper_rule = set(zip(P.app, P.Version))
ga = pd.read_csv(f"{C}/figures/table_ga.csv").set_index("kernel")

rows = []
for app, g in t.groupby("app", sort=False):
    o = ok[ok.app == app]
    fit = o[o.fits_kv260 == True]
    fastest = P[P.app == app].sort_values("Latency_msec").iloc[0]
    fr = t[(t.app == app) & (t.row == fastest.Version)]
    best_tr = fit.kv_worst_ms.min()
    name = NAMES[app]
    rows.append({
        "kernel": name, "transferred": len(g), "paper_rule_pareto": int(sum((app, v) in paper_rule for v in g.row)),
        "not_done_1h": int(len(g) - len(o)), "fit_pct": 100 * fit.shape[0] / len(g),
        "exact_latency_pct": 100 * np.mean(np.isclose(o.ratio, 1, rtol=0.005)),
        "median_ratio": o.ratio.median(),
        "latency_spearman": spearmanr(o.ds_latency_ms, o.kv_worst_ms)[0] if len(o) > 3 else np.nan,
        **{f"{u}_x": (o[f"kv_{u}"] / o[f"ds_{u}"].replace(0, np.nan)).median() for u in CAP},
        "fastest_zcu104_fits": bool(fr.fits_kv260.iloc[0]) if len(fr) else None,
        "best_transferred_ms": best_tr,
        "kv260_ga_true_best_ms": ga.loc[name, "true_best_worst_case_ms"],
        "ga_believed_best_ms": ga.loc[name, "ga_believed_best_ms"],
    })
T = pd.DataFrame(rows)
T["ga_over_transferred"] = T.best_transferred_ms / T.kv260_ga_true_best_ms
T["ga_fake_gain"] = T.kv260_ga_true_best_ms / T.ga_believed_best_ms
T.to_csv(f"{RES}/transfer_kv260_summary.csv", index=False)
say("## ZCU104 (2021.1, dataset) -> KV260 (2022.2), 10 ns, lane C re-synthesis, worst-case latency")
say(T.round(3).to_string(index=False))
nk = ok[ok.app != "rodinia-knn-1-tiling"]
say(f"- {len(t)} designs transferred, {len(ok)} finished normally, {int((t.fits_kv260 == False).sum())} don't fit the KV260")
say(f"- Excluding KNN (T): {np.mean(np.isclose(nk.ratio, 1, rtol=0.005)):.0%} reproduce latency within 0.5%, "
    f"Spearman {spearmanr(nk.ds_latency_ms, nk.kv_worst_ms)[0]:.3f}; KNN (T) Spearman {T.set_index('kernel').latency_spearman['KNN (T)']:.3f}")
say(f"- Resource growth on KV260 (median, all kernels): DSP {np.nanmedian(T.DSP_x):.2f}x, FF {np.nanmedian(T.FF_x):.2f}x, "
    f"LUT {np.nanmedian(T.LUT_x):.2f}x vs capacity ratio DSP {CAP['DSP']:.2f}, FF/LUT {CAP['FF']:.2f}")
say(f"- Paper protocol (move the single fastest ZCU104 Pareto design): fits KV260 in "
    f"{int(T.fastest_zcu104_fits.sum())}/{len(T)} kernels ({', '.join(T.kernel[~T.fastest_zcu104_fits.astype(bool)])} don't)")
say(f"- KV260 GA true best vs best fitting transferred design: {', '.join(f'{k} {v:.3f}x' for k, v in zip(T.kernel, T.ga_over_transferred))}")
say(f"- GA objective (best-case latency) overstated the gain: {', '.join(f'{k} {v:.1f}x' for k, v in zip(T.kernel, T.ga_fake_gain) if v > 1.01)}")

# Part A cross-check
a = pd.read_csv(A_CSV)
m = a.merge(t, left_on=["App", "Version_ZCU104"], right_on=["app", "row"])
say(f"\n## Part A cross-check: {len(a)} KV260 rows ({a.App.nunique()} kernels), {len(m)} overlap with lane C")
agree = np.isclose(m.Latency_KV260_ms, m.kv_worst_ms, rtol=0.005)
say(f"- Latency agrees on {int(agree.sum())}/{len(m)}; disagreements: " +
    "; ".join(f"{r.Version_ZCU104}: A {r.Latency_KV260_ms:.4f} vs C worst-case {r.kv_worst_ms:.4f} ms" for _, r in m[~agree].iterrows()))
g2 = a[a.App == "machsuite-gemm-ncubed"]
say(f"- GEMM (n^3), only in part A: latency ratio KV260/ZCU104 median {(g2.Latency_KV260_ms / g2.Latency_ZCU104_ms).median():.3f}, "
    f"min {(g2.Latency_KV260_ms / g2.Latency_ZCU104_ms).min():.3f}: the low ratios need the worst-case latency before use")

# ---------------------------------------------------------------- Fig. B: transfer ratio per kernel
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.linewidth": 0.6})
INK, MUTED, MARK = "#222222", "#777777", "#2B5C8A"
fig, ax = plt.subplots(figsize=(3.5, 1.9))
order = list(NAMES)
for i, app in enumerate(order, 1):
    o = ok[ok.app == app]
    y = o.ratio.values
    x = i + (np.random.default_rng(i).random(len(y)) - 0.5) * 0.5
    fits = o.fits_kv260.values.astype(bool)
    ax.scatter(x[fits], y[fits], s=5, color=MARK, alpha=0.5, lw=0)
    ax.scatter(x[~fits], y[~fits], s=10, marker="x", color=INK, lw=0.7)
    ax.hlines(np.median(y), i - 0.3, i + 0.3, color=INK, lw=1.2)
    ax.text(i, 2.12, f"n={len(g := t[t.app == app])}", ha="center", fontsize=6, color=MUTED)
ax.axhline(1, color=MUTED, lw=0.6, ls="--")
ax.set_xticks(range(1, len(order) + 1), [NAMES[a] for a in order], rotation=25, ha="right")
ax.set_ylim(0.7, 2.2); ax.set_ylabel("Latency KV260 / ZCU104")
ax.scatter([], [], s=10, marker="x", color=INK, lw=0.7, label="does not fit KV260")
ax.legend(frameon=False, fontsize=6, loc="center left")
fig.savefig(f"{FIG}/figB_transfer.pdf", bbox_inches="tight"); fig.savefig(f"{FIG}/figB_transfer.png", dpi=250, bbox_inches="tight")

# ---------------------------------------------------------------- Table: board (KNN (T), KV260 board, PYNQ)
tb = pd.read_csv(f"{C}/figures/table_board.csv")
def med(design, mhz): return float(tb[(tb.design == design) & (tb.fclk_mhz == mhz)].median_ms.iloc[0])
B = [("No directives", "baseline", 38805531, 76554267, "+0.224", 172),
     ("ZCU104 Pareto \\#433", "ZCU104 design 433", 4290575, 4341775, "+0.211", 160),
     ("KV260 GA fastest", "KV260 GA design", 2752524, 2418700, "$-$1.533", 122)]
lines = ["\\begin{table}[t]\\centering\\footnotesize", "\\caption{KNN (tiled) on the KV260 board (PYNQ): measured vs HLS cycles at 100\\,MHz, and the same design rebuilt for 300\\,MHz.}",
         "\\label{tab:board}", "\\setlength{\\tabcolsep}{2.5pt}", "\\resizebox{\\columnwidth}{!}{\\begin{tabular}{@{}lrrrrrr@{}}", "\\toprule",
         "& \\multicolumn{3}{c}{Built for 100\\,MHz} & \\multicolumn{3}{c}{Built for 300\\,MHz} \\\\",
         "\\cmidrule(lr){2-4}\\cmidrule(l){5-7}",
         "Design & Meas./HLS & Static & Max OK & HLS cycles & WNS & Speedup \\\\",
         "& cycles & Fmax (MHz) & clock (MHz) & 300 vs 100 & (ns) & 300 vs 100 \\\\", "\\midrule"]
for label, key, c100, c300, wns, fmax in B:
    vs = float(tb[(tb.design == key) & (tb.fclk_mhz == 100)].vs_hls_pct.iloc[0])
    okc = tb[(tb.design == key) & (tb.correct == True)].fclk_mhz.max()
    k300 = [d for d in tb.design.unique() if d.startswith(key.split(" design")[0] if key != "baseline" else "baseline,") and "300 MHz" in d]
    sp = med(key, 100) / float(tb[(tb.design == k300[0]) & (tb.fclk_mhz == 300)].median_ms.iloc[0])
    sp_s = f"{sp:.2f}$\\times$" + ("$^\\dagger$" if wns.startswith("$") else "")
    lines.append(f"{label} & +{vs:.1f}\\% & {fmax} & {okc:.0f} & {c300 / c100:.2f}$\\times$ & {wns} & {sp_s} \\\\")
lines += ["\\bottomrule", "\\end{tabular}}",
          "\\\\[2pt]\\raggedright\\scriptsize Static Fmax (MHz) from post-route timing of the 100\\,MHz build; Max OK (MHz): highest tested clock with correct output (tested 100, 150, 214.3, 250, 300). HLS cycles: the 300\\,MHz build vs the 100\\,MHz build. Speedup: measured wall time, 300\\,MHz build vs 100\\,MHz build. $^\\dagger$Fails timing at 300\\,MHz (achieved $\\approx$206\\,MHz) but ran correctly there; within specification (measured cycles at 206\\,MHz): 2.24$\\times$.", "\\end{table}"]
open(f"{RES}/t_board.tex", "w").write("\n".join(lines) + "\n")
say("\n## Board table written: results/t_board.tex")
say(f"- Baseline rebuilt for 300 MHz: {76554267 / 38805531:.2f}x the cycles -> only {med('baseline', 100) / 255.215:.2f}x faster than the 100 MHz build, "
    f"while the 100 MHz bitstream overclocked to 300 MHz runs {med('baseline', 100) / med('baseline', 300):.2f}x faster and stays correct")
say(f"- GA fastest rebuilt for 300 MHz: WNS -1.533 ns -> achieved period {3.333 + 1.533:.3f} ns (~{1000 / 4.866:.0f} MHz); "
    f"effective latency {2418700 * 4.866e-6:.2f} ms -> {med('KV260 GA design', 100) / (2418700 * 4.866e-6):.2f}x vs measured 100 MHz build")
open(f"{RES}/integration_summary.md", "w").write("\n".join(out) + "\n")
