## ZCU104 (2021.1, dataset) -> KV260 (2022.2), 10 ns, lane C re-synthesis, worst-case latency
   kernel  transferred  paper_rule_pareto  not_done_1h  fit_pct  exact_latency_pct  median_ratio  latency_spearman  DSP_x  FF_x  LUT_x  fastest_zcu104_fits  best_transferred_ms  kv260_ga_true_best_ms  ga_believed_best_ms  ga_over_transferred  ga_fake_gain
   MD KNN           20                  7            0  100.000            100.000         1.000             1.000  1.400   2.0  2.000                 True                0.025                  0.025                0.025                1.000         1.000
     SPMV           13                  1            0  100.000             76.923         1.000             1.000  2.000   3.0  2.000                 True                0.025                  0.025                0.002                1.000        14.698
Stencil2D          168                  5            0   99.405             86.310         1.000             0.979  1.333   6.0  3.500                False                0.121                  0.121                0.002                1.000        71.206
Stencil3D          219                 12            0   99.087             76.712         1.000             0.892  1.500   3.0  2.333                False                0.222                  0.222                0.017                1.000        12.965
  KNN (B)            2                  1            0  100.000            100.000         1.000               NaN    NaN   NaN    NaN                 True               20.972                 20.972               20.972                1.000         1.000
  KNN (T)          228                  6            8   92.544             16.818         1.966             0.127  1.500  17.0  3.222                False               28.488                 27.525               27.525                1.035         1.000
- 650 designs transferred, 642 finished normally, 16 don't fit the KV260
- Excluding KNN (T): 82% reproduce latency within 0.5%, Spearman 0.982; KNN (T) Spearman 0.127
- Resource growth on KV260 (median, all kernels): DSP 1.50x, FF 3.00x, LUT 2.33x vs capacity ratio DSP 1.38, FF/LUT 1.97
- Paper protocol (move the single fastest ZCU104 Pareto design): fits KV260 in 3/6 kernels (Stencil2D, Stencil3D, KNN (T) don't)
- KV260 GA true best vs best fitting transferred design: MD KNN 1.000x, SPMV 1.000x, Stencil2D 1.000x, Stencil3D 1.000x, KNN (B) 1.000x, KNN (T) 1.035x
- GA objective (best-case latency) overstated the gain: SPMV 14.7x, Stencil2D 71.2x, Stencil3D 13.0x

## Part A cross-check: 15 KV260 rows (3 kernels), 6 overlap with lane C
- Latency agrees on 5/6; disagreements: stencil_8.c: A 0.0536 vs C worst-case 0.8348 ms
- GEMM (n^3), only in part A: latency ratio KV260/ZCU104 median 0.999, min 0.223: the low ratios need the worst-case latency before use

## Board table written: results/t_board.tex
- Baseline rebuilt for 300 MHz: 1.97x the cycles -> only 1.52x faster than the 100 MHz build, while the 100 MHz bitstream overclocked to 300 MHz runs 3.00x faster and stays correct
- GA fastest rebuilt for 300 MHz: WNS -1.533 ns -> achieved period 4.866 ns (~206 MHz); effective latency 11.77 ms -> 2.46x vs measured 100 MHz build
