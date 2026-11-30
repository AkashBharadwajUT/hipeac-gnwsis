"""Offline reproduction of GNOSIS R1, R3, R4 and the R5 inputs, from the shipped dataset only.

Usage: python3 offline.py <GNWSIS repo> <master.parquet> <out dir>
Writes CSVs, LaTeX tables and summary.md into <out dir>.
"""
import math, os, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from paretoset import paretoset

repo, master, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
d = pd.read_parquet(master)
CFG = [c for c in d.columns if c.startswith(("Array_", "OuterLoop_", "InnerLoop_"))]
UTIL = ["BRAM", "DSP", "FF", "LUT"]
TOTAL = {"ZCU104": {"BRAM": 624, "DSP": 1728, "FF": 460800, "LUT": 230400},
         "U200": {"BRAM": 4320, "DSP": 6840, "FF": 2364480, "LUT": 1182240}}
lines = []
def say(s=""):
    lines.append(s); print(s)

# ---------------------------------------------------------------- R1
T2 = {"machsuite-gemm-blocked": 3736, "machsuite-gemm-ncubed": 1710, "machsuite-md-knn": 288,
      "machsuite-sort-radix": 5561, "machsuite-spmv-ellpack": 240, "machsuite-stencil2d": 1437,
      "machsuite-stencil3d": 5032, "machsuite-viterbi": 4718, "rodinia-backprop-0-baseline-back": 240,
      "rodinia-backprop-0-baseline-forward": 4944, "rodinia-backprop-1-tiling-back": 5140,
      "rodinia-hotspot-0-baseline": 1287, "rodinia-hotspot-1-tiling": 5156, "rodinia-hotspot-2-pipeline": 5755,
      "rodinia-hotspot-3-unroll": 5754, "rodinia-kmeans-0-baseline": 766, "rodinia-kmeans-1-tiling": 5702,
      "rodinia-kmeans-2-pipeline": 5701, "rodinia-kmeans-3-unroll": 5670, "rodinia-knn-0-baseline": 144,
      "rodinia-knn-1-tiling": 4506, "rodinia-knn-2-pipeline": 4900, "rodinia-knn-3-unroll": 5462,
      "rodinia-knn-4-doublebuffer": 4317, "rodinia-knn-5-coalescing": 5676, "rodinia_cfd_flux_0_baseline_0": 192,
      "rodinia_cfd_step_factor_0_baseline_0": 48, "rodinia_cfd_step_factor_1_tiling_0": 3617,
      "rodinia_cfd_step_factor_2_pipeline_0": 3010, "rodinia_cfd_step_factor_3_unroll_0": 4944,
      "rodinia_cfd_step_factor_4_doublebuffer_0": 5595, "rodinia_cfd_step_factor_5_coalescing_0": 5754,
      "rodinia_dilate_0_baseline_0": 2388, "rodinia_dilate_1_tiling_0": 5656, "rodinia_dilate_2_pipeline_0": 5600,
      "rodinia_dilate_3_pipeline_0": 5760, "rodinia_lavaMD_0_baseline": 3617, "rodinia_lavaMD_1_tiling_0": 5685,
      "rodinia_lavaMD_1_tiling_1": 5739, "rodinia_lavaMD_2_pipeline_0": 5695, "rodinia_lc_gicov_0_baseline_0": 4524,
      "rodinia_lc_mgvf_0_baseline_0": 1388, "rodinia_lud_1_tiling_0": 5760, "rodinia_pathfinder_0_baseline_0": 4320,
      "rodinia_pathfinder_4_doublebuffer_0": 4791, "rodinia_streamcluster_0_baseline_0": 384,
      "rodinia_streamcluster_1_tiling_0": 5667, "rodinia_streamcluster_2_pipeline_1": 5429,
      "rodinia_streamcluster_3_doublebuffer_0": 5196, "rodinia_streamcluster_4_coalescing_0": 5678,
      "serrano-kalman-filter": 5760, "spcl_example_00": 48, "spcl_example_01": 48, "spcl_example_03": 5142,
      "spcl_example_05": 3744}
cnt = d.groupby("app").size()
r1 = pd.DataFrame({"csv_rows": cnt, "table2": pd.Series(T2)}).fillna(0).astype(int)
r1["diff"] = r1.csv_rows - r1.table2
r1.to_csv(f"{out}/r1_per_app_counts.csv")
n = len(d)
say("## R1 dataset statistics")
say(f"- Shipped CSVs: {n:,} rows, {d.app.nunique()} apps; Table 2: {sum(T2.values()):,} rows, {len(T2)} kernels; text: ~219K")
for app, r in r1[r1["diff"] != 0].iterrows():
    say(f"- Mismatch {app}: CSV {r.csv_rows:,} vs Table 2 {r.table2:,} (diff {r['diff']:+,})")
k = d[d.app == "serrano-kalman-filter"].groupby(["device", "mhz"]).size()
say(f"- Kalman rows per scenario: {k.to_dict()}")
say(f"- Not synthesizable: {int(d.failed.sum()):,} ({d.failed.mean():.1%}; paper 16.7%), of which "
    f"{int(((d.Latency_msec == 0)).sum()):,} have latency 0 and all utilisations 101")
nf = int((d.synthesizable & ~d.feasible).sum())
say(f"- Synthesizable but not feasible: {nf:,} ({nf / n:.1%}; paper 1.8%)")
say(f"- Feasible: {int(d.feasible.sum()):,} ({d.feasible.mean():.1%}; paper 81.5%)")
ns = int(d.latency_sentinel.sum())
say(f"- Feasible rows whose latency is the 1,000,000 ms placeholder (unknown latency): {int((d.feasible & d.latency_sentinel).sum()):,} "
    f"in {d[d.feasible & d.latency_sentinel].app.nunique()} apps; excluded from all latency/speedup/Pareto analysis")
f = d[d.valid]
say(f"- Feasible latency range: {f.Latency_msec.min() * 1e3:.3f} us to {f.Latency_msec.max() / 1e3:.1f} s (paper 0.03 us to 201.3 s)")
s = d[d.synthesizable]
say(f"- HLS time (synthesizable): {s.Synthesis_Time_sec.min():.0f} s to {s.Synthesis_Time_sec.max() / 60:.0f} min, "
    f"mean {s.Synthesis_Time_sec.mean() / 60:.1f} min; all rows mean {d.Synthesis_Time_sec.mean() / 60:.1f} min (paper ~12.5 min)")
dups = int(d.duplicated(["app", "Device", "clock_ns"] + CFG).sum())
say(f"- Repeated configurations (same app, device, clock, directives): {dups:,} rows")
say(f"- Apps without a baseline row (no speedup possible): {sorted(d.loc[d.base_latency_ms.isna(), 'app'].unique())}")

# ---------------------------------------------------------------- Pareto fronts
fe = d[d.valid].copy()
parts = []
for (app, dev, clk), g in fe.groupby(["app", "device", "clock_ns"]):
    g = g.drop_duplicates(CFG)
    m = paretoset(g[["Latency_msec", "total_util"]], sense=["min", "min"])
    parts.append(g[m])
P = pd.concat(parts, ignore_index=True)
for u in UTIL:
    P[f"n{u}"] = [int(p / 100 * TOTAL[dv][u]) for p, dv in zip(P[f"{u}_Utilization_percentage"], P.device)]
P.drop(columns=["base_synth_s"]).to_csv(f"{out}/pareto.csv", index=False)
say("\n## Pareto fronts (repo rule: min latency, min total utilisation; per app x device x clock)")
say(f"- {len(P):,} Pareto designs; per scenario: {P.groupby(['device', 'mhz']).size().to_dict()}")

# ---------------------------------------------------------------- R3 frequency scaling, ZCU104
def gm(x):
    x = x.dropna(); return float(np.exp(np.log(x).mean()))
say("\n## R3 frequency scaling (ZCU104 Pareto designs, apps with a baseline)")
Z = P[(P.device == "ZCU104") & P.speedup.notna()]
r3 = Z.groupby("mhz").agg(n=("speedup", "size"), mean=("speedup", "mean"), median=("speedup", "median"),
                          min=("speedup", "min"), max=("speedup", "max"),
                          geomean=("speedup", gm), hls_min_mean=("Synthesis_Time_sec", lambda x: x.mean() / 60),
                          hls_s_min=("Synthesis_Time_sec", "min"), hls_s_max=("Synthesis_Time_sec", "max"))
r3.to_csv(f"{out}/r3_frequency.csv")
say(r3.round(3).to_string())
m = r3["mean"]; h = r3["hls_min_mean"]
say(f"- Mean speedup at 100 MHz: {m[100]:.1f}x (paper 19.9x); range {r3['min'][100]:.1e} to {r3['max'][100]:.1f} (paper 3e-3 to 139.9)")
say(f"- 200 vs 100 MHz, ratio of mean speedups: {m[200] / m[100]:.2f}x (paper 1.63x); geomean ratio {r3.geomean[200] / r3.geomean[100]:.2f}x")
say(f"- 300 vs 200 MHz: {m[300] / m[200]:.2f}x; 300 vs 100 MHz: {m[300] / m[100]:.2f}x (paper 1.18x, 'excluding outliers', reference unstated)")
# 300 MHz excluding outliers: drop top 1% of speedups
q = Z[Z.mhz == 300].speedup; qq = q[q <= q.quantile(0.99)]
say(f"- 300 MHz mean without top 1% outliers: {qq.mean():.1f}x -> vs 200: {qq.mean() / m[200]:.2f}x, vs 100: {qq.mean() / m[100]:.2f}x")
say(f"- Mean HLS time of Pareto designs at 100 MHz: {h[100]:.2f} min (paper 3.25 min); "
    f"200 MHz {h[200] / h[100] - 1:+.1%} (paper +16.4%), 300 MHz {h[300] / h[100] - 1:+.1%} (paper +54.4%)")
fast = P[P.device == "ZCU104"].groupby(["app", "mhz"]).Latency_msec.min().unstack()
r_21 = (fast[100] / fast[200]).dropna(); r_32 = (fast[200] / fast[300]).dropna(); r_31 = (fast[100] / fast[300]).dropna()
say(f"- Baseline-free check, fastest design per app (geomean over {len(r_21)} apps): 200 vs 100 MHz {gm(r_21):.2f}x faster; "
    f"300 vs 200 MHz {gm(r_32):.2f}x; 300 vs 100 MHz {gm(r_31):.2f}x; 300 MHz slower than 200 MHz in {int((r_32 < 1).sum())} apps")
say(f"- Median speedup 100/200/300 MHz: {r3['median'][100]:.1f} / {r3['median'][200]:.1f} / {r3['median'][300]:.1f} -> "
    f"200 vs 100 {r3['median'][200] / r3['median'][100]:.2f}x, 300 vs 200 {r3['median'][300] / r3['median'][200]:.2f}x")
pd.DataFrame({"fastest_100": fast[100], "fastest_200": fast[200], "fastest_300": fast[300]}).to_csv(f"{out}/r3_fastest_per_app.csv")
ff = P[P.device == "ZCU104"].groupby("mhz")["FF_Utilization_percentage"].mean()
say(f"- Mean FF utilisation of Pareto designs 300 vs 200 MHz: {ff[300] - ff[200]:+.1f} points (paper: +3% average increase)")

# ---------------------------------------------------------------- R4 ZCU104 vs U200 at 100 MHz
say("\n## R4 ZCU104 vs U200, Pareto designs at 100 MHz")
A = P[P.mhz == 100]
r4 = A.groupby("device").agg(speedup_mean=("speedup", "mean"), speedup_gm=("speedup", gm),
                             BRAM=("nBRAM", "mean"), DSP=("nDSP", "mean"), FF=("nFF", "mean"), LUT=("nLUT", "mean"),
                             n=("app", "size"))
r4.to_csv(f"{out}/r4_devices.csv")
say(r4.round(2).to_string())
say(f"- U200/ZCU104 mean speedup: {r4.speedup_mean.U200 / r4.speedup_mean.ZCU104:.2f}x (paper 1.33x); "
    f"geomean ratio {r4.speedup_gm.U200 / r4.speedup_gm.ZCU104:.2f}x")
for u, paper in [("DSP", "2x"), ("FF", "1.78x"), ("LUT", "1.34x")]:
    say(f"- {u}: U200/ZCU104 {r4[u].U200 / r4[u].ZCU104:.2f}x (paper {paper})")
say(f"- BRAM: ZCU104/U200 {r4.BRAM.ZCU104 / r4.BRAM.U200:.2f}x lower on U200 (paper 1.89x)")

# ---------------------------------------------------------------- R5 inputs: transfer set + offline match
say("\n## R5 transfer set (most latency-efficient Pareto design per app, source at 100 MHz)")
src = P[P.mhz == 100].sort_values("Latency_msec").groupby(["app", "device"]).head(1)
TARGETS = {"ZCU104": [("ZCU104", 5.0), ("ZCU104", 3.33), ("U200", 10.0), ("U200", 5.0), ("U200", 3.33), ("KV260", 10.0)],
           "U200": [("U200", 5.0), ("U200", 3.33), ("ZCU104", 10.0), ("ZCU104", 5.0), ("ZCU104", 3.33)]}
rows = []
key = d.assign(cfg=d[CFG].astype(str).agg("|".join, axis=1))
idx = key.set_index(["app", "device", "clock_ns", "cfg"])
for _, r in src.iterrows():
    cfg = "|".join(r[CFG].astype(str))
    for tdev, tclk in TARGETS[r.device]:
        hit = None
        if tdev != "KV260" and (r.app, tdev, tclk, cfg) in idx.index:
            hit = idx.loc[(r.app, tdev, tclk, cfg)]
            hit = hit.iloc[0] if isinstance(hit, pd.DataFrame) else hit
        rows.append({"app": r.app, "src_device": r.device, "src_clock_ns": 10.0, "version": r.Version,
                     "target_device": tdev, "target_clock_ns": tclk,
                     "src_latency_ms": r.Latency_msec, "src_speedup": r.speedup,
                     "in_dataset": hit is not None,
                     "dataset_target_latency_ms": None if hit is None else hit.Latency_msec,
                     "dataset_target_feasible": None if hit is None else bool(hit.feasible)})
TS = pd.DataFrame(rows)
TS.to_csv(f"{out}/transfer_set.csv", index=False)
say(f"- {len(src)} source designs, {len(TS)} (design, target) pairs; already present in the dataset "
    f"(same directives synthesised in the target scenario): {int(TS.in_dataset.sum())} "
    f"({TS[TS.target_device != 'KV260'].in_dataset.mean():.0%} of non-KV260 pairs)")
best = P.groupby(["app", "device", "clock_ns"]).speedup.max().rename("actual_best_speedup")
m5 = TS[TS.in_dataset & (TS.dataset_target_feasible == True)].merge(
    best, left_on=["app", "target_device", "target_clock_ns"], right_index=True, how="left")
bl = d.drop_duplicates(["app", "device", "clock_ns"]).set_index(["app", "device", "clock_ns"]).base_latency_ms
m5["transferred_speedup"] = [bl.get((a, t, c)) / l if l and l < 1e6 else np.nan
                             for a, t, c, l in zip(m5.app, m5.target_device, m5.target_clock_ns, m5.dataset_target_latency_ms)]
m5.to_csv(f"{out}/r5_offline_matched.csv", index=False)
say("- Partial offline R5 (only pairs whose directives already exist in the target scenario; biased subset, preliminary):")
for (sdev, tdev, tclk), g in m5.groupby(["src_device", "target_device", "target_clock_ns"]):
    g = g.dropna(subset=["transferred_speedup", "actual_best_speedup"])
    if len(g):
        say(f"  - {sdev}@100 -> {tdev}@{int(round(1000 / tclk))} MHz: n={len(g)}, mean actual/transferred = "
            f"{g.actual_best_speedup.mean() / g.transferred_speedup.mean():.2f}x")
say("- Everything not in the dataset needs synthesis (Part A grid). KV260 pairs always do.")

# ---------------------------------------------------------------- golden-check candidates
say("\n## Golden-check candidates (ZCU104, 100 MHz, feasible, reproducible rows only)")
def is_pow2(x): return x > 1 and (x & (x - 1)) == 0
bad_apps, bad_rows = [], pd.Series(False, index=d.index)
nonpow2 = pd.Series(False, index=d.index); over = pd.Series(False, index=d.index)
for app in d.app.unique():
    info = [l.strip().split(",") for l in open(f"{repo}/data/ApplicationDataset/{app}/kernel_info.txt") if l.strip()][1:]
    lab = {p[0]: p for p in info}
    mp = dict(l.strip().split(",") for l in open(f"{repo}/data/ApplicationAPLMapping/{app}.txt") if l.strip())
    if set(lab) - set(mp.values()):
        bad_apps.append(app)
    sub = d.app == app
    for col, l in mp.items():
        p = lab[l]; v = d.loc[sub, col].astype(str)
        def ok(x, p=p):
            t = x.split("_")
            if t[0] in ("NDIR", "pipeline", "complete", "nan"): return True
            if t[0] == "unroll":
                return len(t) == 1 or (is_pow2(int(t[1])) and int(t[1]) < int(p[2]))
            if t[0] in ("block", "cyclic"):
                f, dim = int(t[1]), int(t[2])
                size = int(p[3 + dim]) if len(p) > 3 + dim else None
                return is_pow2(f) and (size is None or f < size)
            return False
        bad_rows.loc[v.index] |= ~v.map(ok)
        def fac(x):
            t = x.split("_")
            return int(t[1]) if t[0] in ("unroll", "block", "cyclic") and len(t) > 1 else None
        fv = v.map(fac)
        nonpow2.loc[v.index] |= fv.map(lambda f: f is not None and f == f and not is_pow2(int(f)))
        lim = (lambda x: int(p[2])) if p[1] == "loop" else (lambda x: int(p[3 + int(x.split("_")[2])]) if x.split("_")[0] in ("block","cyclic") and len(p) > 3 + int(x.split("_")[2]) else None)
        over.loc[v.index] |= np.array([f is not None and f == f and lim(x) is not None and f > lim(x) for f, x in zip(fv, v)])
say(f"- Kernels with an action point missing from the CSV mapping: {len(bad_apps)} (plan: 17)")
say(f"- Breakdown: non-power-of-2 factor {int(nonpow2.sum()):,} rows ({nonpow2.mean():.1%}); factor > dimension/tripcount {int(over.sum()):,} ({over.mean():.1%}); either {int((nonpow2|over).sum()):,} ({(nonpow2|over).mean():.1%})")
say(f"- Stricter rule (factor >= size): {int(bad_rows.sum()):,} rows ({bad_rows.mean():.1%}); not used, since factor == size occurs throughout the data")
bad_rows = nonpow2 | over   # factor == size occurs in the data, so the generator produces it
pool = d[(d.device == "ZCU104") & (d.clock_ns == 10.0) & d.valid & ~bad_rows & ~d.app.isin(bad_apps)
         & ~d.duplicated(["app", "Device", "clock_ns"] + CFG, keep=False)]
gc = (pool.sort_values("Synthesis_Time_sec").groupby("app").head(40)   # cheap rows first
      .sample(frac=1, random_state=1).groupby("app").head(6).sort_values(["app", "Version"]))
gc = gc[["app", "Version", "Device", "clock_ns", "Latency_msec", "Synthesis_Time_sec"] +
        [f"{u}_Utilization_percentage" for u in UTIL]]
gc.to_csv(f"{out}/golden_check_candidates.csv", index=False)
say(f"- {len(gc)} candidate rows from {gc.app.nunique()} kernels (up to 6 each, from each kernel's 40 fastest-to-synthesise rows); "
    f"median dataset HLS time {gc.Synthesis_Time_sec.median():.0f} s")
pd.Series(bad_apps, name="app").to_csv(f"{out}/excluded_kernels.csv", index=False)

open(f"{out}/summary.md", "w").write("\n".join(lines) + "\n")
