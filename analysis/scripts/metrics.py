"""Comparison metrics for teammates' synthesis results against the GNOSIS dataset.

Expected result CSV (one row per synthesis), column names exactly:
  app, src_device, src_clock_ns, version,          -> which dataset row the directives came from
  tool, target_device, target_clock_ns,            -> where it was synthesised (device: ZCU104 / U200 / KV260)
  status,                                          -> ok / failed / timeout
  cycles, latency_ms, BRAM, DSP, FF, LUT, synth_s  -> utilisation in %
Place-and-route CSVs add: wns_ns, impl_BRAM, impl_DSP, impl_FF, impl_LUT (utilisation in %).

Usage:
  python3 metrics.py drift    --master master.parquet --new grid.csv --out dir   # golden check, tool versions (R6)
  python3 metrics.py transfer --master master.parquet --new grid.csv --out dir [--actual kv260_ga.csv]   # R5
  python3 metrics.py fidelity --new pnr.csv --out dir                                                    # extension
  python3 metrics.py selftest --master master.parquet --out dir                                          # synthetic check
"""
import argparse, os
import numpy as np
import pandas as pd
from paretoset import paretoset
from scipy.stats import pearsonr, spearmanr

UTIL = ["BRAM", "DSP", "FF", "LUT"]
DEV = {"xczu7ev-ffvc1156-2-e": "ZCU104", "xcu200-fsgd2104-2-e": "U200", "xck26-sfvc784-2LV-c": "KV260"}
KEY = ["app", "src_device", "src_clock_ns", "version"]


def load_new(path):
    n = pd.read_csv(path, dtype={"tool": str, "version": str})
    for c in ("src_device", "target_device"):
        n[c] = n[c].replace(DEV)
    for c in ("src_clock_ns", "target_clock_ns"):
        n[c] = n[c].astype(float).round(2)
    n["feasible"] = (n.status == "ok") & (n[UTIL] <= 100).all(axis=1) & (n.latency_ms > 0)
    n["total_util"] = n[UTIL].replace(0, 1).sum(axis=1)
    return n


def load_ref(master):
    d = pd.read_parquet(master)
    r = d.rename(columns={"device": "src_device", "clock_ns": "src_clock_ns", "Version": "version",
                          "Latency_msec": "latency_ms", "Synthesis_Time_sec": "synth_s"})
    for u in UTIL:
        r[u] = r[f"{u}_Utilization_percentage"]
    r["feasible"] = r["valid"]
    r["cycles"] = np.where(r.valid, np.round(r.latency_ms * 1e6 / r.src_clock_ns), np.nan)
    keep = KEY + ["latency_ms", "cycles", "synth_s", "feasible", "total_util", "speedup", "base_latency_ms"] + UTIL
    return r[keep].drop_duplicates(KEY)


def pareto_mask(g):
    return paretoset(g[["latency_ms", "total_util"]], sense=["min", "min"]) if len(g) else np.array([], bool)


def drift(ref, new, out, label):
    """Same directives, same device/clock as the dataset row (golden check) or a new tool/device (R6)."""
    m = new.merge(ref, on=KEY, suffixes=("", "_ref"), how="left", indicator=True)
    unmatched = int((m._merge == "left_only").sum())
    m = m[m._merge == "both"].drop(columns="_merge")
    rows = []
    for (tool, tdev, tclk), g in m.groupby(["tool", "target_device", "target_clock_ns"]):
        both = g[g.feasible & g.feasible_ref]
        r = {"tool": tool, "target_device": tdev, "target_clock_ns": tclk, "n_paired": len(g), "n_both_feasible": len(both),
             "flip_feasible_to_infeasible": int((g.feasible_ref & ~g.feasible).sum()),
             "flip_infeasible_to_feasible": int((~g.feasible_ref & g.feasible).sum())}
        if len(both) >= 3:
            same_clock = (both.target_clock_ns == both.src_clock_ns).all() and (both.target_device == both.src_device).all()
            r["cycles_exact_match_pct"] = 100 * float((both.cycles == both.cycles_ref).mean())
            r["latency_spearman"] = spearmanr(both.latency_ms, both.latency_ms_ref)[0]
            r["latency_pearson_log"] = pearsonr(np.log(both.latency_ms), np.log(both.latency_ms_ref))[0]
            r["latency_pearson_raw"] = pearsonr(both.latency_ms, both.latency_ms_ref)[0]   # comparable to paper 7.2
            r["latency_median_abs_err_pct"] = 100 * float((both.latency_ms / both.latency_ms_ref - 1).abs().median())
            for u in UTIL:
                x, y = both[u], both[f"{u}_ref"]
                ok = x.nunique() > 1 and y.nunique() > 1
                r[f"{u}_spearman"] = spearmanr(x, y)[0] if ok else np.nan
                r[f"{u}_pearson_raw"] = pearsonr(x, y)[0] if ok else np.nan
                r[f"{u}_exact_match_pct"] = 100 * float((x == y).mean()) if same_clock else np.nan
            # Pareto stability per app: of the reference Pareto designs (within the paired set), how many stay Pareto?
            keep, jac, same_best = [], [], []
            for _, a in both.groupby("app"):
                if len(a) < 2: continue
                pr = set(a.version[pareto_mask(a.rename(columns={"latency_ms": "_l"}).assign(
                    latency_ms=a.latency_ms_ref, total_util=a.total_util_ref))])
                pn = set(a.version[pareto_mask(a)])
                keep.append(len(pr & pn) / len(pr)); jac.append(len(pr & pn) / len(pr | pn))
                same_best.append(a.loc[a.latency_ms.idxmin(), "version"] == a.loc[a.latency_ms_ref.idxmin(), "version"])
            r["pareto_retained_pct"] = 100 * np.mean(keep) if keep else np.nan
            r["pareto_jaccard"] = np.mean(jac) if jac else np.nan
            r["fastest_design_unchanged_pct"] = 100 * np.mean(same_best) if same_best else np.nan
        rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(f"{out}/{label}_summary.csv", index=False)
    per = []   # per kernel: what the report's tool paragraph quotes
    for (tool, app), g in m[m.feasible & m.feasible_ref].groupby(["tool", "app"]):
        r = g.latency_ms / g.latency_ms_ref
        per.append({"tool": tool, "app": app, "n": len(g), "median_ratio": r.median(),
                    "within_0.5pct": 100 * float((r.sub(1).abs() <= 0.005).mean()),
                    "spearman": spearmanr(g.latency_ms, g.latency_ms_ref)[0] if len(g) > 2 and g.latency_ms.nunique() > 1 else np.nan,
                    "cycles_exact_pct": 100 * float((g.cycles == g.cycles_ref).mean())})
    pd.DataFrame(per).to_csv(f"{out}/{label}_per_kernel.csv", index=False)
    print(pd.DataFrame(per).round(3).to_string(index=False))
    m.to_csv(f"{out}/{label}_paired.csv", index=False)
    print(f"{label}: {len(m)} paired rows, {unmatched} unmatched (check the key columns)\n" + res.round(3).T.to_string())
    return res


def transfer(ref, new, out, actual=None):
    """Fig. 10 protocol: speedup of transferred designs vs the best design found by exploration on the target."""
    t = new[new.feasible].copy()
    base = ref.drop_duplicates(["app", "src_device", "src_clock_ns"]).set_index(["app", "src_device", "src_clock_ns"]).base_latency_ms
    if actual is not None:   # e.g. KV260 GA results with their own baselines: columns app, target_device, target_clock_ns, latency_ms, base_latency_ms
        a = actual.assign(speedup=actual.base_latency_ms / actual.latency_ms)
        best = a.groupby(["app", "target_device", "target_clock_ns"]).speedup.max()
        tb = a.drop_duplicates(["app", "target_device", "target_clock_ns"]).set_index(["app", "target_device", "target_clock_ns"]).base_latency_ms
    else:
        best = ref[ref.feasible].groupby(["app", "src_device", "src_clock_ns"]).speedup.max()
        best.index.names = ["app", "target_device", "target_clock_ns"]; tb = base
    t["target_base_ms"] = [tb.get((a, d, c), np.nan) for a, d, c in zip(t.app, t.target_device, t.target_clock_ns)]
    t["transferred_speedup"] = t.target_base_ms / t.latency_ms
    t["actual_best_speedup"] = [best.get((a, d, c), np.nan) for a, d, c in zip(t.app, t.target_device, t.target_clock_ns)]
    t.to_csv(f"{out}/transfer_paired.csv", index=False)
    s = (t.dropna(subset=["transferred_speedup", "actual_best_speedup"])
         .groupby(["src_device", "src_clock_ns", "target_device", "target_clock_ns"])
         .agg(n=("app", "size"), transferred_mean=("transferred_speedup", "mean"), actual_mean=("actual_best_speedup", "mean")))
    s["actual_over_transferred"] = s.actual_mean / s.transferred_mean
    fails = new.groupby(["src_device", "target_device", "target_clock_ns"]).feasible.apply(lambda x: int((~x).sum())).rename("infeasible_after_transfer")
    s = s.join(fails, on=["src_device", "target_device", "target_clock_ns"])
    s.to_csv(f"{out}/transfer_summary.csv")
    print(s.round(2).to_string())
    return s


def fidelity(new, out):
    """HLS estimate vs place-and-route: achieved period, effective latency, Pareto survival."""
    p = new.copy()
    p["achieved_period_ns"] = p.target_clock_ns - p.wns_ns          # WNS < 0 -> longer period than targeted
    p["timing_met"] = p.wns_ns >= 0
    p["fmax_mhz"] = 1000 / p.achieved_period_ns
    p["eff_latency_ms"] = p.cycles * np.maximum(p.target_clock_ns, p.achieved_period_ns) / 1e6
    p["latency_inflation"] = p.eff_latency_ms / p.latency_ms
    for u in UTIL:
        p[f"{u}_impl_over_hls"] = p[f"impl_{u}"] / p[u].replace(0, np.nan)
    p["impl_total_util"] = p[[f"impl_{u}" for u in UTIL]].replace(0, 1).sum(axis=1)
    rows = []
    for (tool, dev, clk), g in p.groupby(["tool", "target_device", "target_clock_ns"]):
        kept = []
        for _, a in g.groupby("app"):
            if len(a) < 2: continue
            hls = set(a.version[pareto_mask(a)])
            impl = set(a.version[paretoset(a[["eff_latency_ms", "impl_total_util"]], sense=["min", "min"])])
            kept.append(len(hls & impl) / len(hls))
        rows.append({"tool": tool, "target_device": dev, "target_clock_ns": clk, "n": len(g),
                     "timing_met_pct": 100 * g.timing_met.mean(), "median_fmax_mhz": g.fmax_mhz.median(),
                     "median_latency_inflation": g.latency_inflation.median(),
                     "max_latency_inflation": g.latency_inflation.max(),
                     **{f"median_{u}_impl_over_hls": g[f"{u}_impl_over_hls"].median() for u in UTIL},
                     "hls_pareto_survives_pct": 100 * np.mean(kept) if kept else np.nan})
    res = pd.DataFrame(rows)
    p.to_csv(f"{out}/fidelity_paired.csv", index=False); res.to_csv(f"{out}/fidelity_summary.csv", index=False)
    print(res.round(3).T.to_string())
    return res


def selftest(master, out):
    """Fake results built from the dataset, so every code path runs before real data arrives."""
    rng = np.random.default_rng(0)
    ref = load_ref(master)
    pool = ref[(ref.src_device == "ZCU104") & (ref.src_clock_ns == 10.0) & ref.feasible]
    s = pool.groupby("app").head(8).reset_index(drop=True)
    rows = []
    for tool, noise in (("2022.2", 0.0), ("2025.2", 0.1)):
        g = s.copy(); g["tool"] = tool; g["target_device"] = "ZCU104"; g["target_clock_ns"] = 10.0; g["status"] = "ok"
        g["cycles"] = np.round(g.cycles * np.exp(rng.normal(0, noise, len(g))))
        g["latency_ms"] = g.cycles * 10.0 / 1e6
        for u in UTIL:
            g[u] = np.clip(np.round(g[u] * np.exp(rng.normal(0, 2 * noise, len(g)))), 0, 120)
        rows.append(g)
    fake = pd.concat(rows)[KEY + ["tool", "target_device", "target_clock_ns", "status", "cycles", "latency_ms", "synth_s"] + UTIL]
    fake.to_csv(f"{out}/selftest_input.csv", index=False)
    new = load_new(f"{out}/selftest_input.csv")
    res = drift(ref, new, out, "selftest_drift")
    exact = res.loc[res.tool == "2022.2", "cycles_exact_match_pct"].iloc[0]
    assert exact == 100, f"identical inputs must match 100%, got {exact}"
    pn = new.assign(wns_ns=rng.normal(0.2, 0.6, len(new)), **{f"impl_{u}": new[u] * 1.1 for u in UTIL})
    fidelity(pn, out)
    tr = new[new.tool == "2022.2"].assign(target_device="U200")   # pretend the ZCU104 designs were moved to U200
    transfer(ref, tr, out)
    print("\nselftest OK: identical copy matches 100%; noisy copy shows drift; fidelity path runs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["drift", "transfer", "fidelity", "selftest"])
    ap.add_argument("--master"); ap.add_argument("--new"); ap.add_argument("--actual"); ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="drift")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    if a.cmd == "drift": drift(load_ref(a.master), load_new(a.new), a.out, a.label)
    elif a.cmd == "transfer": transfer(load_ref(a.master), load_new(a.new), a.out, pd.read_csv(a.actual) if a.actual else None)
    elif a.cmd == "fidelity": fidelity(load_new(a.new), a.out)
    else: selftest(a.master, a.out)
