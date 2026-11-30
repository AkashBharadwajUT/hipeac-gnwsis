"""Convert part A's ZCU104 re-synthesis CSV (zcu104_synthesis.py output) into the metrics.py schema,
after checking that the run is usable.

Usage: python3 convert_partA.py <zcu104_*_results.csv> <tool version, e.g. 2022.2> <out.csv>
Then:  python3 metrics.py drift --master results/master.parquet --new <out.csv> --out results/zcu104_<tool> --label zcu104_<tool>

Checks (the script stops if one fails):
  1. Directives were applied: Pragmas is not '{}' everywhere, and every kernel with five or more designs gives
     more than one cycle count (the 23 Nov run failed both).
  2. Known answers from lane C (ZCU104 part, Vitis 2022.2, GenHLSOptimizer's Tcl), when those rows are present:
     rodinia-knn-1-tiling  workload_470.cpp  3,213,328 cycles (32.13 ms)
     rodinia_pathfinder_0_baseline_0  workload_30.cpp  1,056,270 cycles (10.56 ms)
     Within 1%; a miss usually means the Tcl lacks GenHLSOptimizer's
     'config_compile -pipeline_loops 0' and 'config_array_partition -complete_threshold 0 -throughput_driven off'.
"""
import sys
import pandas as pd

src, tool, out = sys.argv[1:4]
a = pd.read_csv(src)
ver = "row" if "row" in a.columns else "Version_ZCU104"
app = "app" if "app" in a.columns else "App"

problems = []
if (a["Pragmas"].astype(str).str.strip() == "{}").all():
    problems.append("Pragmas is '{}' for every row: no directive was applied")
u = a[a["Synth_OK"] == True].groupby(app)["Cycles_ZCU104"].agg(["size", "nunique"])
flat = u[(u["size"] >= 5) & (u["nunique"] == 1)]   # tiny kernels may legitimately repeat
if len(flat):
    problems.append(f"one cycle count for all designs of: {', '.join(flat.index)}")

KNOWN = {("rodinia-knn-1-tiling", "workload_470.cpp"): 3213328,
         ("rodinia_pathfinder_0_baseline_0", "workload_30.cpp"): 1056270}
for (k, v), cyc in KNOWN.items():
    r = a[(a[app] == k) & (a[ver].astype(str) == v)]
    if len(r):
        got = float(r["Cycles_ZCU104"].iloc[0])
        status = "ok" if abs(got / cyc - 1) <= 0.01 else "MISMATCH"
        print(f"known answer {k} {v}: {got:,.0f} cycles vs {cyc:,} expected -> {status}")
        if status != "ok":
            problems.append(f"known answer {k} {v} off by {got / cyc - 1:+.1%} (check the Tcl config lines)")

if problems:
    sys.exit("NOT USABLE:\n  - " + "\n  - ".join(problems))

o = pd.DataFrame({
    "app": a[app], "src_device": "ZCU104", "src_clock_ns": 10.0, "version": a[ver].astype(str),
    "tool": str(tool), "target_device": "ZCU104", "target_clock_ns": 10.0,
    "status": a["Synth_OK"].map({True: "ok"}).fillna("failed"),
    "cycles": a["Cycles_ZCU104"], "latency_ms": a["Latency_ZCU104_ms"],
    "BRAM": a["BRAM_ZCU104_pct"], "DSP": a["DSP_ZCU104_pct"], "FF": a["FF_ZCU104_pct"], "LUT": a["LUT_ZCU104_pct"],
    "synth_s": float("nan")})
o.to_csv(out, index=False)
print(f"wrote {len(o)} rows ({int((o.status == 'ok').sum())} ok) to {out}")
