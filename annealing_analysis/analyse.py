#!/usr/bin/env python3
"""
Comprehensive analysis: original vs improved annealing
Experiments: E1_seed · E2_iters · E3_init_ops · E4_revert · E5_corner · E6_temp
Designs: gcd · aes
"""

import io, textwrap
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from pathlib import Path

OUT = Path(__file__).parent / "figures"
OUT.mkdir(exist_ok=True)

# ── Colour palette ─────────────────────────────────────────────────────────────
C_ORIG = "#2196F3"   # blue  – original
C_IMP  = "#FF5722"   # deep-orange – improved
C_GCD  = "#4CAF50"   # green  – gcd accent
C_AES  = "#9C27B0"   # purple – aes accent
ALPHA  = 0.80

# ── Embedded data ──────────────────────────────────────────────────────────────
RAW_GCD = """exp_group,design,method,seed,iters,initial_ops,revert_after,corner,temp_mode,baseline_wns_ps,baseline_tns_ps,final_wns_ps,final_tns_ps,runtime_ms,wns_delta_pct,tns_delta_pct,status
E1_seed,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16298,81.1,86.6,ok
E1_seed,gcd,improved,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15033,82.7,83.2,ok
E1_seed,gcd,original,189,90,5,none,fast,n/a,-430.88,-15641.01,-238.77,-8377.13,13300,44.6,46.4,ok
E1_seed,gcd,improved,189,90,5,none,fast,auto,-430.88,-15641.01,-64.12,-2132.99,14705,85.1,86.4,ok
E1_seed,gcd,original,777,90,5,none,fast,n/a,-430.88,-15641.01,-99.04,-3257.20,12801,77.0,79.2,ok
E1_seed,gcd,improved,777,90,5,none,fast,auto,-430.88,-15641.01,-199.97,-6944.44,14413,53.6,55.6,ok
E1_seed,gcd,original,1234,90,5,none,fast,n/a,-430.88,-15641.01,-213.57,-7830.65,13651,50.4,49.9,ok
E1_seed,gcd,improved,1234,90,5,none,fast,auto,-430.88,-15641.01,-615.07,-23197.64,12492,-42.7,-48.3,ok
E1_seed,gcd,original,9999,90,5,none,fast,n/a,-430.88,-15641.01,-215.56,-8103.65,12140,50.0,48.2,ok
E1_seed,gcd,improved,9999,90,5,none,fast,auto,-430.88,-15641.01,-149.91,-4591.87,13988,65.2,70.6,ok
E2_iters,gcd,original,42,20,5,none,fast,n/a,-430.88,-15641.01,-604.31,-23356.36,3807,-40.3,-49.3,ok
E2_iters,gcd,improved,42,20,5,none,fast,auto,-430.88,-15641.01,-615.07,-23197.64,3608,-42.7,-48.3,ok
E2_iters,gcd,original,42,30,5,none,fast,n/a,-430.88,-15641.01,-604.31,-23356.36,5353,-40.3,-49.3,ok
E2_iters,gcd,improved,42,30,5,none,fast,auto,-430.88,-15641.01,-169.37,-6184.26,4827,60.7,60.5,ok
E2_iters,gcd,original,42,60,5,none,fast,n/a,-430.88,-15641.01,-84.08,-2697.21,10441,80.5,82.8,ok
E2_iters,gcd,improved,42,60,5,none,fast,auto,-430.88,-15641.01,-129.55,-3019.00,9386,69.9,80.7,ok
E2_iters,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16353,81.1,86.6,ok
E2_iters,gcd,improved,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,14861,82.7,83.2,ok
E2_iters,gcd,original,42,150,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,26147,81.1,86.6,ok
E2_iters,gcd,improved,42,150,5,none,fast,auto,-430.88,-15641.01,-51.72,-1379.73,23137,88.0,91.2,ok
E3_init_ops,gcd,original,42,90,3,none,fast,n/a,-430.88,-15641.01,-60.26,-2397.43,13661,86.0,84.7,ok
E3_init_ops,gcd,improved,42,90,3,none,fast,auto,-430.88,-15641.01,-64.12,-2132.99,14218,85.1,86.4,ok
E3_init_ops,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16318,81.1,86.6,ok
E3_init_ops,gcd,improved,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15024,82.7,83.2,ok
E3_init_ops,gcd,original,42,90,10,none,fast,n/a,-430.88,-15641.01,-67.24,-1886.84,15995,84.4,87.9,ok
E3_init_ops,gcd,improved,42,90,10,none,fast,auto,-430.88,-15641.01,-77.06,-2434.88,17424,82.1,84.4,ok
E3_init_ops,gcd,original,42,90,20,none,fast,n/a,-430.88,-15641.01,-111.22,-3653.38,16754,74.2,76.6,ok
E3_init_ops,gcd,improved,42,90,20,none,fast,auto,-430.88,-15641.01,-200.03,-6475.31,17754,53.6,58.6,ok
E4_revert,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16508,81.1,86.6,ok
E4_revert,gcd,improved,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,14844,82.7,83.2,ok
E4_revert,gcd,original,42,90,5,5,fast,n/a,-430.88,-15641.01,-68.83,-2132.67,17215,84.0,86.4,ok
E4_revert,gcd,improved,42,90,5,5,fast,auto,-430.88,-15641.01,-62.42,-2009.85,14778,85.5,87.2,ok
E4_revert,gcd,original,42,90,5,10,fast,n/a,-430.88,-15641.01,-82.05,-2291.15,16707,81.0,85.4,ok
E4_revert,gcd,improved,42,90,5,10,fast,auto,-430.88,-15641.01,-81.04,-2615.80,15478,81.2,83.3,ok
E4_revert,gcd,original,42,90,5,20,fast,n/a,-430.88,-15641.01,-68.17,-2505.08,15651,84.2,84.0,ok
E4_revert,gcd,improved,42,90,5,20,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15134,82.7,83.2,ok
E5_corner,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16627,81.1,86.6,ok
E5_corner,gcd,improved,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15069,82.7,83.2,ok
E5_corner,gcd,original,42,90,5,none,slow,n/a,-430.88,-15641.01,-98.29,-3275.48,13920,77.2,79.1,ok
E5_corner,gcd,improved,42,90,5,none,slow,auto,-430.88,-15641.01,-649.44,-24699.40,15520,-50.7,-57.9,ok
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16044,81.1,86.6,ok
E6_temp,gcd,improved,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15058,82.7,83.2,ok
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16677,81.1,86.6,ok
E6_temp,gcd,improved,42,90,5,none,fast,5,-430.88,-15641.01,-113.13,-4006.73,15280,73.7,74.4,ok
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16598,81.1,86.6,ok
E6_temp,gcd,improved,42,90,5,none,fast,20,-430.88,-15641.01,-113.13,-4006.73,15306,73.7,74.4,ok
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16581,81.1,86.6,ok
E6_temp,gcd,improved,42,90,5,none,fast,100,-430.88,-15641.01,-113.13,-4006.73,15139,73.7,74.4,ok
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16747,81.1,86.6,ok
E6_temp,gcd,improved,42,90,5,none,fast,500,-430.88,-15641.01,-113.13,-4006.73,15394,73.7,74.4,ok"""

RAW_AES = """exp_group,design,method,seed,iters,initial_ops,revert_after,corner,temp_mode,baseline_wns_ps,baseline_tns_ps,final_wns_ps,final_tns_ps,runtime_ms,wns_delta_pct,tns_delta_pct,status
E1_seed,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,132789,-175.6,-179.0,ok
E1_seed,aes,improved,42,90,5,none,fast,auto,-30.92,-191.30,-73.56,-152.18,118495,-137.9,20.4,ok
E1_seed,aes,original,189,90,5,none,fast,n/a,-30.92,-191.30,0.00,0.00,121543,100.0,100.0,ok
E1_seed,aes,improved,189,90,5,none,fast,auto,-30.92,-191.30,0.00,0.00,119756,100.0,100.0,ok
E1_seed,aes,original,777,90,5,none,fast,n/a,-30.92,-191.30,-17.14,-17.14,108023,44.6,91.0,ok
E1_seed,aes,improved,777,90,5,none,fast,auto,-30.92,-191.30,0.00,0.00,119182,100.0,100.0,ok
E1_seed,aes,original,1234,90,5,none,fast,n/a,-30.92,-191.30,-17.14,-17.14,104258,44.6,91.0,ok
E1_seed,aes,improved,1234,90,5,none,fast,auto,-30.92,-191.30,-35.25,-85.65,122918,-14.0,55.2,ok
E1_seed,aes,original,9999,90,5,none,fast,n/a,-30.92,-191.30,0.00,0.00,105951,100.0,100.0,ok
E1_seed,aes,improved,9999,90,5,none,fast,auto,-30.92,-191.30,-27.72,-76.12,116497,10.3,60.2,ok
E2_iters,aes,original,42,20,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,30940,-175.6,-179.0,ok
E2_iters,aes,improved,42,20,5,none,fast,auto,-30.92,-191.30,-159.65,-1024.35,35725,-416.3,-435.5,ok
E2_iters,aes,original,42,30,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,44428,-175.6,-179.0,ok
E2_iters,aes,improved,42,30,5,none,fast,auto,-30.92,-191.30,-159.65,-1024.35,49049,-416.3,-435.5,ok
E2_iters,aes,original,42,60,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,82176,-175.6,-179.0,ok
E2_iters,aes,improved,42,60,5,none,fast,auto,-30.92,-191.30,-97.49,-517.49,91966,-215.3,-170.5,ok
E2_iters,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,130163,-175.6,-179.0,ok
E2_iters,aes,improved,42,90,5,none,fast,auto,-30.92,-191.30,-73.56,-152.18,121357,-137.9,20.4,ok
E2_iters,aes,original,42,150,5,none,fast,n/a,-30.92,-191.30,0.00,0.00,229170,100.0,100.0,ok
E2_iters,aes,improved,42,150,5,none,fast,auto,-30.92,-191.30,-37.29,-211.21,187736,-20.6,-10.4,ok
E3_init_ops,aes,original,42,90,3,none,fast,n/a,-30.92,-191.30,0.00,0.00,128127,100.0,100.0,ok
E3_init_ops,aes,improved,42,90,3,none,fast,auto,-30.92,-191.30,-62.06,-354.35,121853,-100.7,-85.2,ok
E3_init_ops,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,133173,-175.6,-179.0,ok
E3_init_ops,aes,improved,42,90,5,none,fast,auto,-30.92,-191.30,-73.56,-152.18,122858,-137.9,20.4,ok
E3_init_ops,aes,original,42,90,10,none,fast,n/a,-30.92,-191.30,-56.00,-263.55,138342,-81.1,-37.8,ok
E3_init_ops,aes,improved,42,90,10,none,fast,auto,-30.92,-191.30,-37.54,-187.46,151758,-21.4,2.0,ok
E3_init_ops,aes,original,42,90,20,none,fast,n/a,-30.92,-191.30,-80.53,-408.50,131825,-160.4,-113.5,ok
E3_init_ops,aes,improved,42,90,20,none,fast,auto,-30.92,-191.30,-13.75,-13.75,168529,55.5,92.8,ok
E4_revert,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,130974,-175.6,-179.0,ok
E4_revert,aes,improved,42,90,5,none,fast,auto,-30.92,-191.30,-73.56,-152.18,120720,-137.9,20.4,ok
E4_revert,aes,original,42,90,5,5,fast,n/a,-30.92,-191.30,-42.04,-162.65,126066,-36.0,15.0,ok
E4_revert,aes,improved,42,90,5,5,fast,auto,-30.92,-191.30,-32.11,-52.39,117161,-3.8,72.6,ok
E4_revert,aes,original,42,90,5,10,fast,n/a,-30.92,-191.30,0.00,0.00,136451,100.0,100.0,ok
E4_revert,aes,improved,42,90,5,10,fast,auto,-30.92,-191.30,-17.14,-17.14,121006,44.6,91.0,ok
E4_revert,aes,original,42,90,5,20,fast,n/a,-30.92,-191.30,-51.17,-245.56,125922,-65.5,-28.4,ok
E4_revert,aes,improved,42,90,5,20,fast,auto,-30.92,-191.30,-53.82,-78.35,121245,-74.1,59.0,ok
E5_corner,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,131913,-175.6,-179.0,ok
E5_corner,aes,improved,42,90,5,none,fast,auto,-30.92,-191.30,-73.56,-152.18,118211,-137.9,20.4,ok
E5_corner,aes,original,42,90,5,none,slow,n/a,-30.92,-191.30,-36.48,-106.59,128193,-18.0,44.3,ok
E5_corner,aes,improved,42,90,5,none,slow,auto,-30.92,-191.30,0.00,0.00,127045,100.0,100.0,ok
E6_temp,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,132375,-175.6,-179.0,ok
E6_temp,aes,improved,42,90,5,none,fast,auto,-30.92,-191.30,-73.56,-152.18,117198,-137.9,20.4,ok
E6_temp,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,129415,-175.6,-179.0,ok
E6_temp,aes,improved,42,90,5,none,fast,5,-30.92,-191.30,-56.13,-329.27,115568,-81.5,-72.1,ok
E6_temp,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,129006,-175.6,-179.0,ok
E6_temp,aes,improved,42,90,5,none,fast,20,-30.92,-191.30,-56.13,-329.27,115536,-81.5,-72.1,ok
E6_temp,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,130151,-175.6,-179.0,ok
E6_temp,aes,improved,42,90,5,none,fast,100,-30.92,-191.30,-56.13,-329.27,116218,-81.5,-72.1,ok
E6_temp,aes,original,42,90,5,none,fast,n/a,-30.92,-191.30,-85.21,-533.69,131728,-175.6,-179.0,ok
E6_temp,aes,improved,42,90,5,none,fast,500,-30.92,-191.30,-56.13,-329.27,115700,-81.5,-72.1,ok"""

df = pd.concat([
    pd.read_csv(io.StringIO(RAW_GCD)),
    pd.read_csv(io.StringIO(RAW_AES)),
], ignore_index=True)

def pct(v):
    return f"{v:+.1f}%"

def bar_pair(ax, labels, orig_vals, imp_vals, title, ylabel,
             *, show_zero=True, ylim=None):
    x = np.arange(len(labels))
    w = 0.35
    b1 = ax.bar(x - w/2, orig_vals, w, label="original", color=C_ORIG, alpha=ALPHA)
    b2 = ax.bar(x + w/2, imp_vals,  w, label="improved",  color=C_IMP,  alpha=ALPHA)
    if show_zero:
        ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold")
    ax.set_ylabel(ylabel, fontsize=8)
    if ylim: ax.set_ylim(ylim)
    # value labels
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, h + 1,
                f"{h:.0f}", ha="center", va="bottom", fontsize=6.5)
    ax.legend(fontsize=7)
    ax.grid(axis="y", alpha=0.3)

def save(fig, name):
    p = OUT / f"{name}.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved → {p}")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 0  – global summary heat-map table (WNS Δ%)
# ══════════════════════════════════════════════════════════════════════════════
def fig0_summary_table():
    print("\n[Fig 0] Global summary table …")
    rows = []
    for (exp, design, method), g in df.groupby(["exp_group","design","method"]):
        rows.append(dict(
            exp=exp, design=design, method=method,
            n=len(g),
            wns_mean=g.wns_delta_pct.mean(),
            wns_min=g.wns_delta_pct.min(),
            wns_max=g.wns_delta_pct.max(),
            tns_mean=g.tns_delta_pct.mean(),
            rt_mean=g.runtime_ms.mean()/1000,
        ))
    tbl = pd.DataFrame(rows).sort_values(["exp","design","method"])
    print("\n── Summary (WNS Δ% | TNS Δ% | runtime s) ──")
    print(tbl.to_string(index=False, float_format=lambda x: f"{x:.1f}"))

    # heat-map
    pivot_wns = tbl.pivot_table(index=["exp","method"], columns="design",
                                 values="wns_mean")
    fig, ax = plt.subplots(figsize=(7, 7))
    data = pivot_wns.values.astype(float)
    im = ax.imshow(data, cmap="RdYlGn", aspect="auto",
                   vmin=-200, vmax=100)
    ax.set_xticks(range(len(pivot_wns.columns)))
    ax.set_xticklabels(pivot_wns.columns, fontsize=10)
    ax.set_yticks(range(len(pivot_wns.index)))
    ax.set_yticklabels([f"{e}  [{m}]" for e,m in pivot_wns.index], fontsize=8)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i,j]
            ax.text(j, i, f"{v:.1f}%", ha="center", va="center",
                    fontsize=8, color="black" if abs(v)<150 else "white")
    plt.colorbar(im, ax=ax, label="mean WNS Δ%  (higher=better)")
    ax.set_title("Mean WNS Δ% heat-map  (all experiments)", fontsize=11, fontweight="bold")
    fig.tight_layout()
    save(fig, "00_summary_heatmap")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 1  – E1 Seed sensitivity
# ══════════════════════════════════════════════════════════════════════════════
def fig1_seed():
    print("\n[Fig 1] E1 seed sensitivity …")
    sub = df[df.exp_group == "E1_seed"].copy()
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    fig.suptitle("E1 – Seed Sensitivity (fixed: iters=90, init_ops=5, fast corner)",
                 fontsize=11, fontweight="bold")

    for row_i, design in enumerate(["gcd", "aes"]):
        d = sub[sub.design == design]
        seeds = sorted(d.seed.unique())
        orig_wns = [d[(d.method=="original")&(d.seed==s)].wns_delta_pct.values[0] for s in seeds]
        imp_wns  = [d[(d.method=="improved")&(d.seed==s)].wns_delta_pct.values[0] for s in seeds]
        orig_tns = [d[(d.method=="original")&(d.seed==s)].tns_delta_pct.values[0] for s in seeds]
        imp_tns  = [d[(d.method=="improved")&(d.seed==s)].tns_delta_pct.values[0] for s in seeds]

        bar_pair(axes[row_i,0], [str(s) for s in seeds],
                 orig_wns, imp_wns,
                 f"{design.upper()} – WNS Δ% by seed", "WNS Δ%")
        bar_pair(axes[row_i,1], [str(s) for s in seeds],
                 orig_tns, imp_tns,
                 f"{design.upper()} – TNS Δ% by seed", "TNS Δ%")

    fig.tight_layout()
    save(fig, "01_E1_seed_sensitivity")

    # print win/loss table
    print("\n  E1 win/loss per seed (improved vs original, WNS Δ%):")
    for design in ["gcd","aes"]:
        d = sub[sub.design==design]
        seeds = sorted(d.seed.unique())
        print(f"\n  {design.upper()}")
        print(f"  {'seed':>6}  {'orig_wns':>10}  {'imp_wns':>10}  {'delta':>8}  winner")
        for s in seeds:
            o = d[(d.method=="original")&(d.seed==s)].wns_delta_pct.values[0]
            i = d[(d.method=="improved")&(d.seed==s)].wns_delta_pct.values[0]
            w = "IMPROVED" if i>o else "original"
            print(f"  {s:>6}  {o:>10.1f}  {i:>10.1f}  {i-o:>+8.1f}  {w}")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 2  – E2 Iteration count
# ══════════════════════════════════════════════════════════════════════════════
def fig2_iters():
    print("\n[Fig 2] E2 iteration count …")
    sub = df[df.exp_group == "E2_iters"]
    iters_all = sorted(sub.iters.unique())

    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    fig.suptitle("E2 – Iteration Count Impact (seed=42, init_ops=5, fast corner)",
                 fontsize=11, fontweight="bold")

    for row_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design]
        orig_wns = [d[(d.method=="original")&(d.iters==it)].wns_delta_pct.values[0] for it in iters_all]
        imp_wns  = [d[(d.method=="improved")&(d.iters==it)].wns_delta_pct.values[0] for it in iters_all]
        orig_tns = [d[(d.method=="original")&(d.iters==it)].tns_delta_pct.values[0] for it in iters_all]
        imp_tns  = [d[(d.method=="improved")&(d.iters==it)].tns_delta_pct.values[0] for it in iters_all]
        orig_rt  = [d[(d.method=="original")&(d.iters==it)].runtime_ms.values[0]/1000 for it in iters_all]
        imp_rt   = [d[(d.method=="improved")&(d.iters==it)].runtime_ms.values[0]/1000 for it in iters_all]

        x = [str(i) for i in iters_all]
        bar_pair(axes[row_i,0], x, orig_wns, imp_wns,
                 f"{design.upper()} – WNS Δ%", "WNS Δ%")
        bar_pair(axes[row_i,1], x, orig_tns, imp_tns,
                 f"{design.upper()} – TNS Δ%", "TNS Δ%")
        bar_pair(axes[row_i,2], x, orig_rt, imp_rt,
                 f"{design.upper()} – Runtime (s)", "seconds", show_zero=False)

    fig.tight_layout()
    save(fig, "02_E2_iterations")

    # convergence line chart
    fig2b, axes2b = plt.subplots(1,2, figsize=(12,4))
    fig2b.suptitle("E2 – WNS convergence curves", fontsize=11, fontweight="bold")
    for col_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design]
        ow = [d[(d.method=="original")&(d.iters==it)].wns_delta_pct.values[0] for it in iters_all]
        iw = [d[(d.method=="improved")&(d.iters==it)].wns_delta_pct.values[0] for it in iters_all]
        ax = axes2b[col_i]
        ax.plot(iters_all, ow, "o-", color=C_ORIG, label="original", linewidth=2)
        ax.plot(iters_all, iw, "s--", color=C_IMP,  label="improved",  linewidth=2)
        ax.axhline(0, color="black", linewidth=0.6, linestyle=":")
        ax.set_xlabel("iterations"); ax.set_ylabel("WNS Δ%")
        ax.set_title(design.upper(), fontweight="bold")
        ax.legend(); ax.grid(alpha=0.3)
    fig2b.tight_layout()
    save(fig2b, "02b_E2_convergence")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 3  – E3 Initial operations
# ══════════════════════════════════════════════════════════════════════════════
def fig3_init_ops():
    print("\n[Fig 3] E3 initial ops …")
    sub = df[df.exp_group == "E3_init_ops"]
    ops_all = sorted(sub.initial_ops.unique())

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("E3 – Initial Ops Count (seed=42, iters=90, fast corner)",
                 fontsize=11, fontweight="bold")

    for row_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design]
        ow = [d[(d.method=="original")&(d.initial_ops==o)].wns_delta_pct.values[0] for o in ops_all]
        iw = [d[(d.method=="improved")&(d.initial_ops==o)].wns_delta_pct.values[0] for o in ops_all]
        ot = [d[(d.method=="original")&(d.initial_ops==o)].tns_delta_pct.values[0] for o in ops_all]
        it = [d[(d.method=="improved")&(d.initial_ops==o)].tns_delta_pct.values[0] for o in ops_all]
        x = [str(o) for o in ops_all]
        bar_pair(axes[row_i,0], x, ow, iw, f"{design.upper()} – WNS Δ%", "WNS Δ%")
        bar_pair(axes[row_i,1], x, ot, it, f"{design.upper()} – TNS Δ%", "TNS Δ%")

    fig.tight_layout()
    save(fig, "03_E3_init_ops")

    # sweet-spot table
    print("\n  E3 WNS Δ% by initial_ops:")
    for design in ["gcd","aes"]:
        d = sub[sub.design==design]
        print(f"\n  {design.upper()}")
        print(f"  {'init_ops':>10}  {'orig_wns':>10}  {'imp_wns':>10}")
        for o in ops_all:
            ov = d[(d.method=="original")&(d.initial_ops==o)].wns_delta_pct.values[0]
            iv = d[(d.method=="improved")&(d.initial_ops==o)].wns_delta_pct.values[0]
            print(f"  {o:>10}  {ov:>10.1f}  {iv:>10.1f}")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 4  – E4 Revert strategy
# ══════════════════════════════════════════════════════════════════════════════
def fig4_revert():
    print("\n[Fig 4] E4 revert …")
    sub = df[df.exp_group == "E4_revert"].copy()
    sub["revert_label"] = sub.revert_after.apply(lambda x: "none" if str(x)=="none" else str(x))
    reverts = ["none","5","10","20"]

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("E4 – Revert-After Strategy (seed=42, iters=90, init_ops=5, fast corner)",
                 fontsize=11, fontweight="bold")

    for row_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design]
        ow=[]; iw=[]; ot=[]; it=[]
        for r in reverts:
            ow.append(d[(d.method=="original")&(d.revert_label==r)].wns_delta_pct.values[0])
            iw.append(d[(d.method=="improved")&(d.revert_label==r)].wns_delta_pct.values[0])
            ot.append(d[(d.method=="original")&(d.revert_label==r)].tns_delta_pct.values[0])
            it.append(d[(d.method=="improved")&(d.revert_label==r)].tns_delta_pct.values[0])
        bar_pair(axes[row_i,0], reverts, ow, iw, f"{design.upper()} – WNS Δ%", "WNS Δ%")
        bar_pair(axes[row_i,1], reverts, ot, it, f"{design.upper()} – TNS Δ%", "TNS Δ%")

    for ax in axes.flat:
        ax.set_xlabel("revert_after")
    fig.tight_layout()
    save(fig, "04_E4_revert")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 5  – E5 Timing corner
# ══════════════════════════════════════════════════════════════════════════════
def fig5_corner():
    print("\n[Fig 5] E5 corner …")
    sub = df[df.exp_group == "E5_corner"]
    corners = ["fast","slow"]

    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    fig.suptitle("E5 – Timing Corner  (seed=42, iters=90, init_ops=5)",
                 fontsize=11, fontweight="bold")

    for row_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design]
        ow = [d[(d.method=="original")&(d.corner==c)].wns_delta_pct.values[0] for c in corners]
        iw = [d[(d.method=="improved")&(d.corner==c)].wns_delta_pct.values[0] for c in corners]
        ot = [d[(d.method=="original")&(d.corner==c)].tns_delta_pct.values[0] for c in corners]
        it = [d[(d.method=="improved")&(d.corner==c)].tns_delta_pct.values[0] for c in corners]
        bar_pair(axes[row_i,0], corners, ow, iw, f"{design.upper()} – WNS Δ%", "WNS Δ%")
        bar_pair(axes[row_i,1], corners, ot, it, f"{design.upper()} – TNS Δ%", "TNS Δ%")

    fig.tight_layout()
    save(fig, "05_E5_corner")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 6  – E6 Temperature mode (improved only)
# ══════════════════════════════════════════════════════════════════════════════
def fig6_temp():
    print("\n[Fig 6] E6 temperature …")
    sub = df[(df.exp_group=="E6_temp") & (df.method=="improved")].copy()
    sub_orig_ref = df[(df.exp_group=="E6_temp") & (df.method=="original")].copy()

    # average the identical original rows (they're repeated)
    orig_ref_wns = sub_orig_ref.groupby("design").wns_delta_pct.mean()
    orig_ref_tns = sub_orig_ref.groupby("design").tns_delta_pct.mean()

    temp_order = ["auto","5","20","100","500"]

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("E6 – Temperature Mode (improved only vs. original baseline)\n"
                 "(seed=42, iters=90, init_ops=5, fast corner)",
                 fontsize=10, fontweight="bold")

    for row_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design].copy()
        wns_vals = [d[d.temp_mode==t].wns_delta_pct.values[0] for t in temp_order]
        tns_vals = [d[d.temp_mode==t].tns_delta_pct.values[0] for t in temp_order]

        orig_wns = orig_ref_wns[design]
        orig_tns = orig_ref_tns[design]

        ax_w = axes[row_i, 0]
        ax_t = axes[row_i, 1]

        x = np.arange(len(temp_order))
        w = 0.6
        bars_w = ax_w.bar(x, wns_vals, w, color=C_IMP, alpha=ALPHA, label="improved")
        ax_w.axhline(orig_wns, color=C_ORIG, linewidth=2, linestyle="--",
                     label=f"original ({orig_wns:.1f}%)")
        ax_w.set_xticks(x); ax_w.set_xticklabels(temp_order, fontsize=8)
        ax_w.set_title(f"{design.upper()} – WNS Δ% by temp_mode", fontsize=9, fontweight="bold")
        ax_w.set_ylabel("WNS Δ%"); ax_w.axhline(0, color="black", lw=0.8, ls=":")
        for b in bars_w:
            ax_w.text(b.get_x()+b.get_width()/2, b.get_height()+0.5,
                      f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=7)
        ax_w.legend(fontsize=7); ax_w.grid(axis="y", alpha=0.3)

        bars_t = ax_t.bar(x, tns_vals, w, color=C_IMP, alpha=ALPHA, label="improved")
        ax_t.axhline(orig_tns, color=C_ORIG, linewidth=2, linestyle="--",
                     label=f"original ({orig_tns:.1f}%)")
        ax_t.set_xticks(x); ax_t.set_xticklabels(temp_order, fontsize=8)
        ax_t.set_title(f"{design.upper()} – TNS Δ% by temp_mode", fontsize=9, fontweight="bold")
        ax_t.set_ylabel("TNS Δ%"); ax_t.axhline(0, color="black", lw=0.8, ls=":")
        for b in bars_t:
            ax_t.text(b.get_x()+b.get_width()/2, b.get_height()+0.5,
                      f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=7)
        ax_t.legend(fontsize=7); ax_t.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    save(fig, "06_E6_temperature")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 7  – Runtime comparison
# ══════════════════════════════════════════════════════════════════════════════
def fig7_runtime():
    print("\n[Fig 7] Runtime comparison …")
    # use E1 rows (multiple seeds, 90 iters)
    sub = df[df.exp_group=="E1_seed"].copy()

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("Runtime comparison  (E1 – various seeds, iters=90)",
                 fontsize=11, fontweight="bold")

    for col_i, design in enumerate(["gcd","aes"]):
        d = sub[sub.design==design]
        seeds = sorted(d.seed.unique())
        ort = [d[(d.method=="original")&(d.seed==s)].runtime_ms.values[0]/1000 for s in seeds]
        irt = [d[(d.method=="improved")&(d.seed==s)].runtime_ms.values[0]/1000 for s in seeds]
        ax = axes[col_i]
        x = np.arange(len(seeds)); w = 0.35
        ax.bar(x-w/2, ort, w, color=C_ORIG, alpha=ALPHA, label="original")
        ax.bar(x+w/2, irt, w, color=C_IMP,  alpha=ALPHA, label="improved")
        ax.set_xticks(x); ax.set_xticklabels([str(s) for s in seeds], fontsize=8)
        ax.set_xlabel("seed"); ax.set_ylabel("Runtime (s)")
        ax.set_title(f"{design.upper()} – runtime by seed", fontweight="bold")
        ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)
        # speedup annotations
        for xi, (o,i) in enumerate(zip(ort,irt)):
            ratio = o/i if i>0 else 1
            ax.text(xi, max(o,i)+0.2, f"{ratio:.2f}×", ha="center", fontsize=7, color="darkgreen")

    fig.tight_layout()
    save(fig, "07_runtime")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 8  – Win/loss radar / summary scorecard
# ══════════════════════════════════════════════════════════════════════════════
def fig8_scorecard():
    print("\n[Fig 8] Scorecard …")
    # Count: for each exp_group, on each design, how many configs does improved beat original on WNS?
    experiments = ["E1_seed","E2_iters","E3_init_ops","E4_revert","E5_corner","E6_temp"]
    designs = ["gcd","aes"]

    scorecard = []
    for exp in experiments:
        sub = df[df.exp_group==exp]
        # determine join key (what varies in this experiment)
        varying = {
            "E1_seed":    "seed",
            "E2_iters":   "iters",
            "E3_init_ops":"initial_ops",
            "E4_revert":  "revert_after",
            "E5_corner":  "corner",
            "E6_temp":    "temp_mode",
        }[exp]
        for design in designs:
            d = sub[sub.design==design]
            configs = d[varying].unique()
            wins = losses = ties = 0
            for cfg in configs:
                o = d[(d.method=="original")&(d[varying]==cfg)].wns_delta_pct.values
                i = d[(d.method=="improved")&(d[varying]==cfg)].wns_delta_pct.values
                if len(o)==0 or len(i)==0: continue
                diff = i[0] - o[0]
                if diff > 0.5: wins += 1
                elif diff < -0.5: losses += 1
                else: ties += 1
            total = wins + losses + ties
            scorecard.append(dict(exp=exp, design=design,
                                  wins=wins, losses=losses, ties=ties,
                                  win_pct=100*wins/total if total else 0))
    sc = pd.DataFrame(scorecard)
    print("\n  IMPROVED vs ORIGINAL – Win/Loss by experiment (WNS Δ%):")
    print(sc.to_string(index=False))

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("Scorecard: improved WINS / TIES / LOSSES vs original (WNS Δ%)",
                 fontsize=11, fontweight="bold")

    for col_i, design in enumerate(designs):
        d = sc[sc.design==design]
        ax = axes[col_i]
        x = np.arange(len(experiments))
        w = 0.25
        ax.bar(x - w,  d.wins.values,   w, color="green",  alpha=0.8, label="win")
        ax.bar(x,      d.ties.values,   w, color="gold",   alpha=0.8, label="tie")
        ax.bar(x + w,  d.losses.values, w, color="tomato", alpha=0.8, label="loss")
        ax.set_xticks(x)
        ax.set_xticklabels([e.split("_")[1] for e in experiments], fontsize=8)
        ax.set_ylabel("# configs")
        ax.set_title(f"{design.upper()} – improved vs original", fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    save(fig, "08_scorecard")

# ══════════════════════════════════════════════════════════════════════════════
# FIG 9  – WNS absolute values scatter (where does it land?)
# ══════════════════════════════════════════════════════════════════════════════
def fig9_absolute_wns():
    print("\n[Fig 9] Absolute final WNS …")
    e1 = df[df.exp_group=="E1_seed"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("E1 – Final WNS (absolute, ps) across seeds  [closer to 0 = better]",
                 fontsize=11, fontweight="bold")
    for col_i, design in enumerate(["gcd","aes"]):
        d = e1[e1.design==design]
        seeds = sorted(d.seed.unique())
        ow = [d[(d.method=="original")&(d.seed==s)].final_wns_ps.values[0] for s in seeds]
        iw = [d[(d.method=="improved")&(d.seed==s)].final_wns_ps.values[0] for s in seeds]
        bsl = d.baseline_wns_ps.values[0]
        ax = axes[col_i]
        x = np.arange(len(seeds)); w = 0.35
        ax.bar(x-w/2, ow, w, color=C_ORIG, alpha=ALPHA, label="original")
        ax.bar(x+w/2, iw, w, color=C_IMP,  alpha=ALPHA, label="improved")
        ax.axhline(bsl, color="black", lw=2, ls="--", label=f"baseline={bsl:.0f}ps")
        ax.axhline(0,   color="red",   lw=1, ls=":",  label="timing-clean (0)")
        ax.set_xticks(x); ax.set_xticklabels([str(s) for s in seeds], fontsize=8)
        ax.set_xlabel("seed"); ax.set_ylabel("WNS (ps)")
        ax.set_title(f"{design.upper()} – final WNS ps", fontweight="bold")
        ax.legend(fontsize=7); ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    save(fig, "09_absolute_wns")

# ══════════════════════════════════════════════════════════════════════════════
# PRINT TEXT REPORT
# ══════════════════════════════════════════════════════════════════════════════
def text_report():
    print("\n" + "="*70)
    print("  COMPREHENSIVE TEXT REPORT")
    print("="*70)

    designs = ["gcd","aes"]
    experiments = {
        "E1_seed":     ("seed",         [42,189,777,1234,9999]),
        "E2_iters":    ("iters",        [20,30,60,90,150]),
        "E3_init_ops": ("initial_ops",  [3,5,10,20]),
        "E4_revert":   ("revert_after", ["none","5","10","20"]),
        "E5_corner":   ("corner",       ["fast","slow"]),
        "E6_temp":     ("temp_mode",    ["auto","5","20","100","500"]),
    }

    for exp, (key, vals) in experiments.items():
        sub = df[df.exp_group==exp].copy()
        if key=="revert_after":
            sub["revert_after"] = sub.revert_after.astype(str)
        print(f"\n{'─'*70}")
        print(f"  {exp}  (varying: {key})")
        print(f"{'─'*70}")
        for design in designs:
            d = sub[sub.design==design]
            print(f"\n  ► {design.upper()}")
            header = f"  {'':>12}  {'WNS orig':>10}  {'WNS imp':>10}  {'ΔWNS':>8}  {'TNS orig':>10}  {'TNS imp':>10}  {'ΔTNS':>8}  {'RT orig(s)':>10}  {'RT imp(s)':>10}  {'speed':>6}"
            print(header)
            print("  " + "-"*(len(header)-2))
            for v in vals:
                vstr = str(v)
                ro = d[(d.method=="original")&(d[key]==v if key!="revert_after" else d[key]==vstr)]
                ri = d[(d.method=="improved")&(d[key]==v if key!="revert_after" else d[key]==vstr)]
                if ro.empty or ri.empty:
                    # try string match
                    ro = d[(d.method=="original")&(d[key].astype(str)==vstr)]
                    ri = d[(d.method=="improved")&(d[key].astype(str)==vstr)]
                if ro.empty or ri.empty:
                    continue
                ow = ro.wns_delta_pct.values[0]; iw = ri.wns_delta_pct.values[0]
                ot = ro.tns_delta_pct.values[0]; it2 = ri.tns_delta_pct.values[0]
                ort = ro.runtime_ms.values[0]/1000; irt = ri.runtime_ms.values[0]/1000
                spd = ort/irt if irt>0 else 1.0
                winner_w = "▲" if iw>ow else ("▼" if iw<ow else "=")
                print(f"  {vstr:>12}  {ow:>10.1f}  {iw:>10.1f}  {winner_w}{iw-ow:>+7.1f}  {ot:>10.1f}  {it2:>10.1f}  {it2-ot:>+8.1f}  {ort:>10.2f}  {irt:>10.2f}  {spd:>6.2f}x")

if __name__ == "__main__":
    print("Generating analysis …")
    fig0_summary_table()
    fig1_seed()
    fig2_iters()
    fig3_init_ops()
    fig4_revert()
    fig5_corner()
    fig6_temp()
    fig7_runtime()
    fig8_scorecard()
    fig9_absolute_wns()
    text_report()
    print(f"\nDone. All figures saved to: {OUT}")
