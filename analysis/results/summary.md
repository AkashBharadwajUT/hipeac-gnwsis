## R1 dataset statistics
- Shipped CSVs: 223,124 rows, 56 apps; Table 2: 215,021 rows, 55 kernels; text: ~219K
- Mismatch rodinia_lud_0_baseline_0: CSV 3,314 vs Table 2 0 (diff +3,314)
- Mismatch serrano-kalman-filter: CSV 10,549 vs Table 2 5,760 (diff +4,789)
- Kalman rows per scenario: {('U200', 100): 955, ('U200', 200): 958, ('U200', 300): 959, ('ZCU104', 100): 960, ('ZCU104', 200): 877, ('ZCU104', 300): 5840}
- Not synthesizable: 37,302 (16.7%; paper 16.7%), of which 37,201 have latency 0 and all utilisations 101
- Synthesizable but not feasible: 4,104 (1.8%; paper 1.8%)
- Feasible: 181,718 (81.4%; paper 81.5%)
- Feasible rows whose latency is the 1,000,000 ms placeholder (unknown latency): 5,497 in 5 apps; excluded from all latency/speedup/Pareto analysis
- Feasible latency range: 0.030 us to 201.3 s (paper 0.03 us to 201.3 s)
- HLS time (synthesizable): 21 s to 175 min, mean 6.4 min; all rows mean 12.5 min (paper ~12.5 min)
- Repeated configurations (same app, device, clock, directives): 6,856 rows
- Apps without a baseline row (no speedup possible): ['rodinia_lud_0_baseline_0', 'rodinia_lud_1_tiling_0', 'spcl_example_01']

## Pareto fronts (repo rule: min latency, min total utilisation; per app x device x clock)
- 2,124 Pareto designs; per scenario: {('U200', 100): 226, ('U200', 200): 222, ('U200', 300): 241, ('ZCU104', 100): 500, ('ZCU104', 200): 475, ('ZCU104', 300): 460}

## R3 frequency scaling (ZCU104 Pareto designs, apps with a baseline)
       n     mean  median  min        max  geomean  hls_min_mean  hls_s_min  hls_s_max
mhz
100  476   22.239  10.019  0.0    139.892    6.253         2.849         25       2758
200  459   35.411  12.183  0.0    277.326    8.437         3.399         26       3157
300  446  513.196  12.586  0.0  54103.175    9.763         4.526         30       3549
- Mean speedup at 100 MHz: 22.2x (paper 19.9x); range 3.3e-04 to 139.9 (paper 3e-3 to 139.9)
- 200 vs 100 MHz, ratio of mean speedups: 1.59x (paper 1.63x); geomean ratio 1.35x
- 300 vs 200 MHz: 14.49x; 300 vs 100 MHz: 23.08x (paper 1.18x, 'excluding outliers', reference unstated)
- 300 MHz mean without top 1% outliers: 76.6x -> vs 200: 2.16x, vs 100: 3.45x
- Mean HLS time of Pareto designs at 100 MHz: 2.85 min (paper 3.25 min); 200 MHz +19.3% (paper +16.4%), 300 MHz +58.9% (paper +54.4%)
- Baseline-free check, fastest design per app (geomean over 55 apps): 200 vs 100 MHz 1.88x faster; 300 vs 200 MHz 1.78x; 300 vs 100 MHz 3.35x; 300 MHz slower than 200 MHz in 4 apps
- Median speedup 100/200/300 MHz: 10.0 / 12.2 / 12.6 -> 200 vs 100 1.22x, 300 vs 200 1.03x
- Mean FF utilisation of Pareto designs 300 vs 200 MHz: +0.8 points (paper: +3% average increase)

## R4 ZCU104 vs U200, Pareto designs at 100 MHz
        speedup_mean  speedup_gm    BRAM     DSP        FF       LUT    n
device
U200           30.14       10.67   46.70  217.97  56077.53  59477.77  226
ZCU104         22.24        6.25  123.89  120.77  34808.83  40739.33  500
- U200/ZCU104 mean speedup: 1.36x (paper 1.33x); geomean ratio 1.71x
- DSP: U200/ZCU104 1.80x (paper 2x)
- FF: U200/ZCU104 1.61x (paper 1.78x)
- LUT: U200/ZCU104 1.46x (paper 1.34x)
- BRAM: ZCU104/U200 2.65x lower on U200 (paper 1.89x)

## R5 transfer set (most latency-efficient Pareto design per app, source at 100 MHz)
- 110 source designs, 605 (design, target) pairs; already present in the dataset (same directives synthesised in the target scenario): 196 (36% of non-KV260 pairs)
- Partial offline R5 (only pairs whose directives already exist in the target scenario; biased subset, preliminary):
  - U200@100 -> U200@300 MHz: n=20, mean actual/transferred = 1.02x
  - U200@100 -> U200@200 MHz: n=20, mean actual/transferred = 1.02x
  - U200@100 -> ZCU104@300 MHz: n=13, mean actual/transferred = 1.00x
  - U200@100 -> ZCU104@200 MHz: n=15, mean actual/transferred = 1.05x
  - U200@100 -> ZCU104@100 MHz: n=16, mean actual/transferred = 1.04x
  - ZCU104@100 -> U200@300 MHz: n=21, mean actual/transferred = 1.00x
  - ZCU104@100 -> U200@200 MHz: n=18, mean actual/transferred = 2.59x
  - ZCU104@100 -> U200@100 MHz: n=20, mean actual/transferred = 2.44x
  - ZCU104@100 -> ZCU104@300 MHz: n=15, mean actual/transferred = 1.01x
  - ZCU104@100 -> ZCU104@200 MHz: n=17, mean actual/transferred = 1.01x
- Everything not in the dataset needs synthesis (Part A grid). KV260 pairs always do.

## Golden-check candidates (ZCU104, 100 MHz, feasible, reproducible rows only)
- Kernels with an action point missing from the CSV mapping: 17 (plan: 17)
- Breakdown: non-power-of-2 factor 0 rows (0.0%); factor > dimension/tripcount 11,237 (5.0%); either 11,237 (5.0%)
- Stricter rule (factor >= size): 21,993 rows (9.9%); not used, since factor == size occurs throughout the data
- 228 candidate rows from 38 kernels (up to 6 each, from each kernel's 40 fastest-to-synthesise rows); median dataset HLS time 61 s
