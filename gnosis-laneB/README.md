# GNΩSIS tool-version drift study: lane B artifact (HiPEAC Student Challenge 2027)

Scripts and results for the ZCU104 tool-version comparison part of our reproduction of
*GNΩSIS: Lessons Learned in Generating a High-Level Synthesis Dataset* (ACM TACO, 2026):
re-synthesis of all 961 transfer designs on the original ZCU104 device with Vitis HLS 2022.2
(the dataset used 2021.1), and a golden-row check with Vitis HLS 2025.2 (top-7 fastest per kernel),
to separate tool-version drift from device-portability effects.

## Environment

| Item | Version |
|---|---|
| HLS | AMD Vitis HLS 2022.2 (re-synthesis, 961 designs); AMD Vitis HLS 2025.2 (golden-row check, 44 designs) |
| Device | ZCU104 `xczu7ev-ffvc1156-2-e` (source/reference device; same as the GNΩSIS dataset) |
| Clock | 10 ns (100 MHz) |
| Python | 3.x with pandas |
| Server | lab server, 128 threads, `/local/scratch/$USER` workspace |
| Transfer designs | `gnosis-laneC/results/transfer/transfer_designs_full.csv` (961 rows from Lane C) |

```bash
# AMD tools as environment modules
module load xilinx/vitis_hls/2022.2   # for the main re-synthesis run
module load xilinx/vitis_hls/2025.2   # for the golden-row check
```

The scripts expect Vitis HLS available via `module load` and use `/local/scratch/$USER` as work space;
adjust `ROOT` and `DEVICE` at the top of `zcu104_synthesis.py` if your paths differ.

## Layout

```
scripts/
  zcu104_synthesis.py   Re-synthesise designs from transfer_designs_full.csv on ZCU104.
                        Flags: --app, --dry-run, --reparse, --top-n N, --out-prefix TAG
  zcu104_analysis.py    Join re-synthesis results with the 2021.1 dataset values and print
                        per-kernel latency-ratio tables.

results/
  zcu104_2022_valid_5kernels.csv            422 designs of five kernels (MD KNN, SPMV, Stencil2D,
                                            Stencil3D, KNN baseline), Vitis HLS 2022.2 on ZCU104, 10 ns.
                                            Directives applied (cycle counts vary per kernel).
                                            This is the run the report uses (Sec. IV-C).
  zcu104_2022_valid_5kernels_paired.csv     Per design: dataset (2021.1) vs 2022.2 latency and resources.
  zcu104_2022_valid_5kernels_per_kernel.csv Median latency ratio, share within 0.5%, Spearman, cycle-exact share.
  zcu104_2022_valid_5kernels_summary.csv    All five kernels together.
  superseded/                               Earlier batches in which the directives were not applied
                                            (one cycle count per kernel). Kept for transparency only;
                                            do not use.
```

## Reproducing

```bash
cd /local/scratch/$USER/gnwsis

# 1. Re-synthesise all 961 transfer designs (Vitis HLS 2022.2, ~4–6 h with parallel nohup jobs)
module load xilinx/vitis_hls/2022.2
for APP in machsuite-md-knn machsuite-spmv-ellpack machsuite-stencil2d machsuite-stencil3d \
           rodinia-knn-0-baseline rodinia-knn-1-tiling rodinia_pathfinder_0_baseline_0; do
    nohup nice python zcu104_synthesis.py --app "$APP" > logs/${APP}.log 2>&1 &
done

# 2. After all jobs finish, reparse saved reports and merge to zcu104_all_results.csv
python zcu104_synthesis.py --reparse

# 3. Golden-row check: top-7 fastest per kernel with Vitis HLS 2025.2
module load xilinx/vitis_hls/2025.2
for APP in ...; do
    nohup nice python zcu104_synthesis.py --app "$APP" --top-n 7 --out-prefix 2025 \
        > logs/${APP}_2025.log 2>&1 &
done
python zcu104_synthesis.py --reparse --out-prefix 2025

# 4. Run analysis and print ratio tables
python zcu104_analysis.py
```

The script writes per-app CSVs to `zcu104_results/` and merges them to `zcu104_all_results.csv`.
See `--dry-run` to preview which rows will be synthesised before committing to a run.

## Key findings (Sec. IV-C of the report)

On the ZCU104 part itself, Vitis HLS 2022.2 reproduces the 2021.1 dataset latency for the five kernels with a valid
run (422 designs): median latency ratio 1.000 in every kernel, 63% of designs cycle-exact, rank correlation 0.98,
Pearson 1.00. Resources shift slightly: after truncating to whole percent, as the dataset does, 69% of DSP, 81% of FF
and 20% of LUT values match exactly. So for these kernels the changes seen on the KV260 are device effects.

| Kernel | Paired designs | Median latency ratio 2022.2 / 2021.1 | Within 0.5% | Latency rank corr. |
|---|---|---|---|---|
| MD KNN | 20 | 1.000 | 90% | 0.67 |
| SPMV | 13 | 1.000 | 77% | 1.00 |
| Stencil2D | 167 | 1.000 | 87% | 0.98 |
| Stencil3D | 217 | 0.999 | 41% | 0.88 |
| KNN (baseline) | 2 | 1.000 | 100% | n/a |

**Not covered:** for KNN (tiled) and Pathfinder the re-runs did not apply their directives, so they are excluded; the
tool effect for KNN (tiled) rests on lane C's test rows on the ZCU104 part (`gnosis-laneC/`). The 2025.2 check
compared directive-free kernels only (identical cycle counts to 2022.2), so it does not show anything about
optimised designs. The runs use Vitis's default scheduling options; GenHLSOptimizer's script also sets
`config_compile -pipeline_loops 0` and `config_array_partition -complete_threshold 0 -throughput_driven off`.

## Notes on reading the results

- **Worst-case latency.** Vitis HLS 2022.2 reports `ClockInfo.Latency` as the *best* case for loops
  with a variable trip count. `zcu104_synthesis.py` reads `LatencyWorst` from
  `ModuleInfo.Metrics.<top>.Latency.LatencyWorst` in `csynth.rpt`. Compare only against
  `ds_latency_ms` from `transfer_designs_full.csv` (also worst-case).
- **1 h rule:** as in the paper, synthesis over 1 h counts as not synthesisable (`Synth_OK = False`).
- **Report paths** (project dir) are deleted after synthesis; raw HLS reports are saved to
  `report_NNNN/` and re-parsed with `--reparse`.
