# Analysis pipeline (offline reproduction and integration)

Scripts and outputs behind the report's offline reproduction (Table I, Fig. 1), the transfer and tool-version numbers
(Fig. 2, Sec. IV-B/C) and the board table (Table II). Python 3 with pandas, numpy, scipy, matplotlib, paretoset, pyarrow.

| Step | Command | Output |
|---|---|---|
| 1. Load the released GNΩSIS CSVs | `python3 scripts/load.py <GNWSIS repo> results/master.parquet` | `results/master.parquet` (not committed; rebuilt by this step) |
| 2. Offline reproduction | `python3 scripts/offline.py <GNWSIS repo> results/master.parquet results` | `summary.md`, `pareto.csv`, `r3_*.csv`, `r4_devices.csv`, `r5_offline_matched.csv`, `excluded_kernels.csv` |
| 3. Table I and Fig. 1 | `python3 scripts/report_assets.py results figures` | `t1_reproduction.tex`, `figures/figA_frequency.*` |
| 4. Lane C integration, Table II, Fig. 2 | `python3 scripts/integrate.py ../gnosis-laneC ../kv260_all_results.csv results figures` | `integration_summary.md`, `transfer_kv260_summary.csv`, `t_board.tex`, `figures/figB_transfer.*` |
| 5. ZCU104 tool check | `python3 scripts/convert_partA.py <zcu104 csv> 2022.2 out.csv` then `python3 scripts/metrics.py drift --master results/master.parquet --new out.csv --out results/zcu104_2022 --label zcu104_2022` | per-kernel and summary CSVs (see `gnosis-laneB/results/`) |

Rules (from the GNΩSIS repository): synthesizable = latency ≥ 0 and no utilisation equal to the 101% failure marker;
feasible = all utilisations ≤ 100%; Pareto = minimum latency and total utilisation per kernel, device and clock;
speedup = directive-free latency ÷ latency for the same kernel, device and clock. Rows with a 1,000,000 ms placeholder
latency (5,497) are excluded from latency statistics. `convert_partA.py` refuses a run in which the directives were
not applied (one cycle count per kernel) or whose known-answer rows do not match.
