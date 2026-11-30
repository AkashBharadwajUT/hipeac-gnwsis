"""Figure A (R3) and Table T1 (reproduction table) from the offline results.

Usage: python3 report_assets.py <results dir> <figures dir>
"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

res, figs = sys.argv[1:3]
P = pd.read_csv(f"{res}/pareto.csv")
fast = pd.read_csv(f"{res}/r3_fastest_per_app.csv", index_col=0)
r3 = pd.read_csv(f"{res}/r3_frequency.csv", index_col=0)
r4 = pd.read_csv(f"{res}/r4_devices.csv", index_col=0)
gm = lambda x: float(np.exp(np.log(x.dropna()).mean()))

plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.linewidth": 0.6})
INK, MUTED, MARK = "#222222", "#777777", "#2B5C8A"
fig, (a, b) = plt.subplots(1, 2, figsize=(3.5, 2.0), gridspec_kw={"wspace": 0.45})

Z = P[(P.device == "ZCU104") & P.speedup.notna()]
data = [Z[Z.mhz == m].speedup for m in (100, 200, 300)]
bp = a.boxplot(data, widths=0.5, showfliers=False, whis=(5, 95), patch_artist=True,
               medianprops=dict(color=INK, lw=1), whiskerprops=dict(color=MUTED, lw=0.6),
               capprops=dict(color=MUTED, lw=0.6), boxprops=dict(facecolor=MARK, alpha=0.25, edgecolor=MARK, lw=0.6))
a.set_yscale("log"); a.set_xticks([1, 2, 3], ["100", "200", "300"]); a.set_xlabel("Clock (MHz)")
a.set_ylabel("Speedup over directive-free")
a.set_title("(a) Speedup", fontsize=8, loc="left")
for i, d in enumerate(data, 1):
    a.text(i, d.median() * 1.35, f"{d.median():.1f}", ha="center", fontsize=6.5, color=INK)

ratios = [fast["fastest_100"] / fast["fastest_200"], fast["fastest_100"] / fast["fastest_300"]]
for i, r in enumerate(ratios, 1):
    r = r.dropna()
    x = i + (np.random.default_rng(0).random(len(r)) - 0.5) * 0.3
    b.scatter(x, r, s=6, color=MARK, alpha=0.6, lw=0)
    b.hlines(r.median(), i - 0.25, i + 0.25, color=INK, lw=1.2)
    b.text(i + 0.3, r.median(), f"{r.median():.2f}x", va="center", fontsize=6.5, color=INK)
for i, ideal in ((1, 2), (2, 3)):
    b.hlines(ideal, i - 0.3, i + 0.3, color=MUTED, lw=0.6, ls="--"); b.text(i - 0.32, ideal, f"clock {ideal}x", ha="right", va="bottom", fontsize=5.5, color=MUTED)
b.set_yscale("log"); b.set_xticks([1, 2], ["200", "300"]); b.set_xlim(0.5, 2.9)
b.set_xlabel("Clock (MHz)"); b.set_ylabel("Latency gain vs 100 MHz")
b.set_ylim(0.3, 10)
n_out = int(sum((r.dropna() > 10).sum() + (r.dropna() < 0.3).sum() for r in ratios))
b.text(0.98, 0.98, f"{n_out} outlier points off-scale", transform=b.transAxes, ha="right", va="top", fontsize=6, color=MUTED)
b.set_title("(b) Fastest design", fontsize=8, loc="left")
fig.savefig(f"{figs}/figA_frequency.pdf", bbox_inches="tight")
fig.savefig(f"{figs}/figA_frequency.png", dpi=250, bbox_inches="tight")

# ---------------------------------------------------------------- Table T1
m = r3["mean"]; h = r3["hls_min_mean"]
r21 = ratios[0].median(); r31 = ratios[1].median()
rows = [
    ("Data", "Designs, Table 2 vs CSVs", "215,021", "223,124", "extra 8,103: Lud baseline 3,314, Kalman 4,789"),
    ("Data", "Feasible / not synth. / not feasible", "81.5 / 16.7 / 1.8\\%", "81.4 / 16.7 / 1.8\\%", "match"),
    ("Data", "Latency range", "0.03\\,$\\mu$s--201.3\\,s", "0.03\\,$\\mu$s--201.3\\,s", "after dropping 5,497 placeholder rows"),
    ("Clock", "Mean speedup, ZCU104 100\\,MHz", "19.9$\\times$", f"{m[100]:.1f}$\\times$", "Pareto designs"),
    ("Clock", "Speedup gain 200 vs 100\\,MHz", "1.63$\\times$", f"{m[200] / m[100]:.2f}$\\times$", "ratio of means"),
    ("Clock", "Speedup gain 300 vs 200\\,MHz", "1.18$\\times$", f"{r3['median'][300] / r3['median'][200]:.2f}$\\times$ median; {m[300] / m[200]:.1f}$\\times$ mean", "means dominated by outliers"),
    ("Clock", "HLS time +200 / +300\\,MHz", "+16.4\\% / +54.4\\%", f"+{h[200] / h[100] - 1:.1%} / +{h[300] / h[100] - 1:.1%}".replace("%", "\\%"), ""),
    ("Clock", "Fastest latency 200/300 vs 100\\,MHz", "--", f"{r21:.2f} / {r31:.2f}$\\times$", "median over kernels; the clock alone gives 2 / 3"),
    ("Device", "U200 vs ZCU104 speedup", "1.33$\\times$", f"{r4.speedup_mean.U200 / r4.speedup_mean.ZCU104:.2f}$\\times$", "100\\,MHz"),
    ("Device", "U200/ZCU104 DSP, FF, LUT", "2, 1.78, 1.34$\\times$",
     f"{r4.DSP.U200 / r4.DSP.ZCU104:.2f}, {r4.FF.U200 / r4.FF.ZCU104:.2f}, {r4.LUT.U200 / r4.LUT.ZCU104:.2f}$\\times$", ""),
    ("Device", "BRAM lower on U200", "1.89$\\times$", f"{r4.BRAM.ZCU104 / r4.BRAM.U200:.2f}$\\times$", ""),
]
tex = ["\\begin{table}[t]\\centering\\footnotesize", "\\caption{Offline reproduction of GN$\\Omega$SIS results from the released data.}",
       "\\label{tab:repro}", "\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}l>{\\raggedright\\arraybackslash}p{3.1cm}>{\\raggedright\\arraybackslash}p{1.9cm}>{\\raggedright\\arraybackslash}p{1.9cm}@{}}", "\\toprule",
       "& Metric & Paper & Ours \\\\", "\\midrule"]
tex += [f"{r[0]} & {r[1]}" + (f" ({r[4]})" if r[4] and r[4] != "match" else "") + f" & {r[2]} & {r[3]} \\\\" for r in rows]
tex += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
open(f"{res}/t1_reproduction.tex", "w").write("\n".join(tex) + "\n")
print("\n".join(tex))
