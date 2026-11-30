"""Build one master table from the shipped GNOSIS CSVs.

Usage: python3 load.py <GNWSIS repo> <out.parquet>

Rules follow the repo (modules/applicationDataAnalyzer.py, dataAggregator.py):
  synthesizable = Latency >= 0 and no utilisation == 101 (repo rule; reproduces the paper's 16.7/1.8 %)
  feasible      = synthesizable and all utilisations <= 100
  total_util    = sum of the 4 utilisation % with 0 replaced by 1
  speedup       = baseline latency (same app, device, clock, no directives) / latency
"""
import glob, os, sys
import numpy as np
import pandas as pd

repo, out = sys.argv[1], sys.argv[2]
UTIL = ["BRAM_Utilization_percentage", "DSP_Utilization_percentage",
        "FF_Utilization_percentage", "LUT_Utilization_percentage"]
DEV = {"xczu7ev-ffvc1156-2-e": "ZCU104", "xcu200-fsgd2104-2-e": "U200"}
MHZ = {10.0: 100, 5.0: 200, 3.33: 300}

frames = []
for f in sorted(glob.glob(f"{repo}/data/CSVS/*.csv")):
    d = pd.read_csv(f)
    d.insert(0, "app", os.path.basename(f)[:-4])
    frames.append(d)
df = pd.concat(frames, ignore_index=True)

df["device"] = df["Device"].map(DEV)
df["clock_ns"] = df["Clock_Period_nsec"].astype(float).round(2)
df["mhz"] = df["clock_ns"].map(MHZ)
df["synthesizable"] = (df["Latency_msec"] >= 0) & (df[UTIL] != 101).all(axis=1)   # repo/paper rule: any 101% = failed;
# also counts 101 runs that finished at exactly 101%. Latency-0-only gives 1.9% not-feasible instead of the paper's 1.8%.
df["failed"] = ~df["synthesizable"]
df["feasible"] = df["synthesizable"] & (df[UTIL] <= 100).all(axis=1)
df["latency_sentinel"] = df["Latency_msec"] >= 1e6          # 1,000,000 ms placeholder: latency unknown
df["valid"] = df["feasible"] & (df["Latency_msec"] > 0) & ~df["latency_sentinel"]
df["total_util"] = df[UTIL].replace(0, 1).sum(axis=1)

base = pd.read_csv(f"{repo}/data/ApplicationBaselineInformation.csv")
base = base.rename(columns={"app_name": "app", "device_id": "Device",
                            "design_latency_msec": "base_latency_ms",
                            "synthesis_time_sec": "base_synth_s"})
base["clock_ns"] = base["clock_period_nsec"].astype(float).round(2)
df = df.merge(base[["app", "Device", "clock_ns", "base_latency_ms", "base_synth_s"]],
              on=["app", "Device", "clock_ns"], how="left")
df["speedup"] = np.where(df["valid"],
                         df["base_latency_ms"] / df["Latency_msec"], np.nan)

df.to_parquet(out, index=False)
print(f"rows={len(df)} apps={df.app.nunique()} failed={int(df.failed.sum())} "
      f"feasible={int(df.feasible.sum())} apps_without_baseline={sorted(df.loc[df.base_latency_ms.isna(), 'app'].unique())}")
