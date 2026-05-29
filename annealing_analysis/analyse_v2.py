#!/usr/bin/env python3
"""
Three-way comparison: original  |  improved_v1  |  improved_v2  (GCD only)
Shows what the fixes changed across every experiment dimension.
"""

import io
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path

OUT = Path(__file__).parent / "figures_v2"
OUT.mkdir(exist_ok=True)

# ── Colour palette ─────────────────────────────────────────────────────────────
C_ORIG = "#2196F3"    # blue
C_V1   = "#FF5722"    # deep-orange
C_V2   = "#4CAF50"    # green
ALPHA  = 0.85

# ══════════════════════════════════════════════════════════════════════════════
# DATA
# ══════════════════════════════════════════════════════════════════════════════
RAW_ORIG = """exp_group,design,method,seed,iters,initial_ops,revert_after,corner,temp_mode,baseline_wns_ps,baseline_tns_ps,final_wns_ps,final_tns_ps,runtime_ms,wns_delta_pct,tns_delta_pct
E1_seed,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16298,81.1,86.6
E1_seed,gcd,original,189,90,5,none,fast,n/a,-430.88,-15641.01,-238.77,-8377.13,13300,44.6,46.4
E1_seed,gcd,original,777,90,5,none,fast,n/a,-430.88,-15641.01,-99.04,-3257.20,12801,77.0,79.2
E1_seed,gcd,original,1234,90,5,none,fast,n/a,-430.88,-15641.01,-213.57,-7830.65,13651,50.4,49.9
E1_seed,gcd,original,9999,90,5,none,fast,n/a,-430.88,-15641.01,-215.56,-8103.65,12140,50.0,48.2
E2_iters,gcd,original,42,20,5,none,fast,n/a,-430.88,-15641.01,-604.31,-23356.36,3807,-40.3,-49.3
E2_iters,gcd,original,42,30,5,none,fast,n/a,-430.88,-15641.01,-604.31,-23356.36,5353,-40.3,-49.3
E2_iters,gcd,original,42,60,5,none,fast,n/a,-430.88,-15641.01,-84.08,-2697.21,10441,80.5,82.8
E2_iters,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16353,81.1,86.6
E2_iters,gcd,original,42,150,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,26147,81.1,86.6
E3_init_ops,gcd,original,42,90,3,none,fast,n/a,-430.88,-15641.01,-60.26,-2397.43,13661,86.0,84.7
E3_init_ops,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16318,81.1,86.6
E3_init_ops,gcd,original,42,90,10,none,fast,n/a,-430.88,-15641.01,-67.24,-1886.84,15995,84.4,87.9
E3_init_ops,gcd,original,42,90,20,none,fast,n/a,-430.88,-15641.01,-111.22,-3653.38,16754,74.2,76.6
E4_revert,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16508,81.1,86.6
E4_revert,gcd,original,42,90,5,5,fast,n/a,-430.88,-15641.01,-68.83,-2132.67,17215,84.0,86.4
E4_revert,gcd,original,42,90,5,10,fast,n/a,-430.88,-15641.01,-82.05,-2291.15,16707,81.0,85.4
E4_revert,gcd,original,42,90,5,20,fast,n/a,-430.88,-15641.01,-68.17,-2505.08,15651,84.2,84.0
E5_corner,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16627,81.1,86.6
E5_corner,gcd,original,42,90,5,none,slow,n/a,-430.88,-15641.01,-98.29,-3275.48,13920,77.2,79.1
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16044,81.1,86.6
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16677,81.1,86.6
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16598,81.1,86.6
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16581,81.1,86.6
E6_temp,gcd,original,42,90,5,none,fast,n/a,-430.88,-15641.01,-81.51,-2088.64,16747,81.1,86.6"""

RAW_V1 = """exp_group,design,method,seed,iters,initial_ops,revert_after,corner,temp_mode,baseline_wns_ps,baseline_tns_ps,final_wns_ps,final_tns_ps,runtime_ms,wns_delta_pct,tns_delta_pct
E1_seed,gcd,improved_v1,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15033,82.7,83.2
E1_seed,gcd,improved_v1,189,90,5,none,fast,auto,-430.88,-15641.01,-64.12,-2132.99,14705,85.1,86.4
E1_seed,gcd,improved_v1,777,90,5,none,fast,auto,-430.88,-15641.01,-199.97,-6944.44,14413,53.6,55.6
E1_seed,gcd,improved_v1,1234,90,5,none,fast,auto,-430.88,-15641.01,-615.07,-23197.64,12492,-42.7,-48.3
E1_seed,gcd,improved_v1,9999,90,5,none,fast,auto,-430.88,-15641.01,-149.91,-4591.87,13988,65.2,70.6
E2_iters,gcd,improved_v1,42,20,5,none,fast,auto,-430.88,-15641.01,-615.07,-23197.64,3608,-42.7,-48.3
E2_iters,gcd,improved_v1,42,30,5,none,fast,auto,-430.88,-15641.01,-169.37,-6184.26,4827,60.7,60.5
E2_iters,gcd,improved_v1,42,60,5,none,fast,auto,-430.88,-15641.01,-129.55,-3019.00,9386,69.9,80.7
E2_iters,gcd,improved_v1,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,14861,82.7,83.2
E2_iters,gcd,improved_v1,42,150,5,none,fast,auto,-430.88,-15641.01,-51.72,-1379.73,23137,88.0,91.2
E3_init_ops,gcd,improved_v1,42,90,3,none,fast,auto,-430.88,-15641.01,-64.12,-2132.99,14218,85.1,86.4
E3_init_ops,gcd,improved_v1,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15024,82.7,83.2
E3_init_ops,gcd,improved_v1,42,90,10,none,fast,auto,-430.88,-15641.01,-77.06,-2434.88,17424,82.1,84.4
E3_init_ops,gcd,improved_v1,42,90,20,none,fast,auto,-430.88,-15641.01,-200.03,-6475.31,17754,53.6,58.6
E4_revert,gcd,improved_v1,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,14844,82.7,83.2
E4_revert,gcd,improved_v1,42,90,5,5,fast,auto,-430.88,-15641.01,-62.42,-2009.85,14778,85.5,87.2
E4_revert,gcd,improved_v1,42,90,5,10,fast,auto,-430.88,-15641.01,-81.04,-2615.80,15478,81.2,83.3
E4_revert,gcd,improved_v1,42,90,5,20,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15134,82.7,83.2
E5_corner,gcd,improved_v1,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15069,82.7,83.2
E5_corner,gcd,improved_v1,42,90,5,none,slow,auto,-430.88,-15641.01,-649.44,-24699.40,15520,-50.7,-57.9
E6_temp,gcd,improved_v1,42,90,5,none,fast,auto,-430.88,-15641.01,-74.62,-2629.04,15058,82.7,83.2
E6_temp,gcd,improved_v1,42,90,5,none,fast,5,-430.88,-15641.01,-113.13,-4006.73,15280,73.7,74.4
E6_temp,gcd,improved_v1,42,90,5,none,fast,20,-430.88,-15641.01,-113.13,-4006.73,15306,73.7,74.4
E6_temp,gcd,improved_v1,42,90,5,none,fast,100,-430.88,-15641.01,-113.13,-4006.73,15139,73.7,74.4
E6_temp,gcd,improved_v1,42,90,5,none,fast,500,-430.88,-15641.01,-113.13,-4006.73,15394,73.7,74.4"""

RAW_V2 = """exp_group,design,method,seed,iters,initial_ops,revert_after,corner,temp_mode,baseline_wns_ps,baseline_tns_ps,final_wns_ps,final_tns_ps,runtime_ms,wns_delta_pct,tns_delta_pct
E1_seed,gcd,improved_v2,42,90,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16767,75.5,81.0
E1_seed,gcd,improved_v2,189,90,5,none,fast,auto,-430.88,-15641.01,-64.12,-2132.99,14998,85.1,86.4
E1_seed,gcd,improved_v2,777,90,5,none,fast,auto,-430.88,-15641.01,-169.37,-6184.26,13485,60.7,60.5
E1_seed,gcd,improved_v2,1234,90,5,none,fast,auto,-430.88,-15641.01,-81.04,-2615.80,16381,81.2,83.3
E1_seed,gcd,improved_v2,9999,90,5,none,fast,auto,-430.88,-15641.01,-81.04,-2615.80,16094,81.2,83.3
E2_iters,gcd,improved_v2,42,20,5,none,fast,auto,-430.88,-15641.01,-104.10,-3737.97,5627,75.8,76.1
E2_iters,gcd,improved_v2,42,30,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,7016,75.5,81.0
E2_iters,gcd,improved_v2,42,60,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,11727,75.5,81.0
E2_iters,gcd,improved_v2,42,90,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16626,75.5,81.0
E2_iters,gcd,improved_v2,42,150,5,none,fast,auto,-430.88,-15641.01,-71.78,-2134.02,25184,83.3,86.4
E3_init_ops,gcd,improved_v2,42,90,3,none,fast,auto,-430.88,-15641.01,-129.65,-4390.64,14580,69.9,71.9
E3_init_ops,gcd,improved_v2,42,90,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16647,75.5,81.0
E3_init_ops,gcd,improved_v2,42,90,10,none,fast,auto,-430.88,-15641.01,-53.12,-1616.53,16775,87.7,89.7
E3_init_ops,gcd,improved_v2,42,90,20,none,fast,auto,-430.88,-15641.01,-256.75,-9062.94,20810,40.4,42.1
E4_revert,gcd,improved_v2,42,90,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16616,75.5,81.0
E4_revert,gcd,improved_v2,42,90,5,5,fast,auto,-430.88,-15641.01,-116.00,-3185.92,17029,73.1,79.6
E4_revert,gcd,improved_v2,42,90,5,10,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16966,75.5,81.0
E4_revert,gcd,improved_v2,42,90,5,20,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16670,75.5,81.0
E5_corner,gcd,improved_v2,42,90,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16814,75.5,81.0
E5_corner,gcd,improved_v2,42,90,5,none,slow,auto,-430.88,-15641.01,-649.44,-24699.40,16981,-50.7,-57.9
E6_temp,gcd,improved_v2,42,90,5,none,fast,auto,-430.88,-15641.01,-105.46,-2968.64,16683,75.5,81.0
E6_temp,gcd,improved_v2,42,90,5,none,fast,5,-430.88,-15641.01,-45.65,-1224.42,17179,89.4,92.2
E6_temp,gcd,improved_v2,42,90,5,none,fast,20,-430.88,-15641.01,-45.65,-1224.42,17521,89.4,92.2
E6_temp,gcd,improved_v2,42,90,5,none,fast,100,-430.88,-15641.01,-45.65,-1224.42,17177,89.4,92.2
E6_temp,gcd,improved_v2,42,90,5,none,fast,500,-430.88,-15641.01,-45.65,-1224.42,17361,89.4,92.2"""

df_o  = pd.read_csv(io.StringIO(RAW_ORIG))
df_v1 = pd.read_csv(io.StringIO(RAW_V1))
df_v2 = pd.read_csv(io.StringIO(RAW_V2))
df = pd.concat([df_o, df_v1, df_v2], ignore_index=True)

# ── helpers ────────────────────────────────────────────────────────────────────
def save(fig, name):
    p = OUT / f"{name}.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved → {p}")

def trio_bar(ax, labels, orig, v1, v2, title, ylabel):
    x = np.arange(len(labels)); w = 0.25
    b_o  = ax.bar(x - w,   orig, w, color=C_ORIG, alpha=ALPHA, label="original")
    b_v1 = ax.bar(x,        v1,  w, color=C_V1,   alpha=ALPHA, label="improved_v1")
    b_v2 = ax.bar(x + w,    v2,  w, color=C_V2,   alpha=ALPHA, label="improved_v2")
    ax.axhline(0, color="black", lw=0.8, ls="--")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold")
    ax.set_ylabel(ylabel, fontsize=8)
    for bar in list(b_o)+list(b_v1)+list(b_v2):
        h = bar.get_height()
        ax.text(bar.get_x()+bar.get_width()/2, h+(0.5 if h>=0 else -2.5),
                f"{h:.1f}", ha="center", va="bottom" if h>=0 else "top",
                fontsize=5.5, rotation=90)
    ax.legend(fontsize=6); ax.grid(axis="y", alpha=0.3)

def delta_bar(ax, labels, v1, v2, title, ylabel="Δ (v2 − v1)"):
    deltas = [b-a for a,b in zip(v1,v2)]
    colors = [C_V2 if d>0 else C_V1 for d in deltas]
    x = np.arange(len(labels))
    bars = ax.bar(x, deltas, 0.55, color=colors, alpha=ALPHA)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight="bold")
    ax.set_ylabel(ylabel, fontsize=8)
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x()+b.get_width()/2, h+(0.3 if h>=0 else -0.3),
                f"{h:+.1f}", ha="center", va="bottom" if h>=0 else "top", fontsize=7)
    green_p = mpatches.Patch(color=C_V2, alpha=ALPHA, label="v2 better")
    red_p   = mpatches.Patch(color=C_V1, alpha=ALPHA, label="v1 better")
    ax.legend(handles=[green_p, red_p], fontsize=7)
    ax.grid(axis="y", alpha=0.3)

# ══════════════════════════════════════════════════════════════════════════════
# FIG A: E1 Seed — three-way + delta
# ══════════════════════════════════════════════════════════════════════════════
def figA_seed():
    print("\n[FigA] E1 seed …")
    sub = df[df.exp_group=="E1_seed"]
    seeds = [42, 189, 777, 1234, 9999]
    slabels = [str(s) for s in seeds]

    def get(method, col):
        return [sub[(sub.method==method)&(sub.seed==s)][col].values[0] for s in seeds]

    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    fig.suptitle("E1 – Seed Sensitivity: original vs improved_v1 vs improved_v2  (GCD)",
                 fontsize=11, fontweight="bold")

    trio_bar(axes[0,0], slabels,
             get("original","wns_delta_pct"),
             get("improved_v1","wns_delta_pct"),
             get("improved_v2","wns_delta_pct"),
             "WNS Δ% by seed", "WNS Δ%")

    trio_bar(axes[0,1], slabels,
             get("original","tns_delta_pct"),
             get("improved_v1","tns_delta_pct"),
             get("improved_v2","tns_delta_pct"),
             "TNS Δ% by seed", "TNS Δ%")

    delta_bar(axes[1,0], slabels,
              get("improved_v1","wns_delta_pct"),
              get("improved_v2","wns_delta_pct"),
              "WNS Δ% change: v2 − v1")

    delta_bar(axes[1,1], slabels,
              get("improved_v1","tns_delta_pct"),
              get("improved_v2","tns_delta_pct"),
              "TNS Δ% change: v2 − v1")

    fig.tight_layout(); save(fig, "A_seed")

# ══════════════════════════════════════════════════════════════════════════════
# FIG B: E2 Iterations
# ══════════════════════════════════════════════════════════════════════════════
def figB_iters():
    print("\n[FigB] E2 iters …")
    sub = df[df.exp_group=="E2_iters"]
    iters = [20, 30, 60, 90, 150]
    ilabels = [str(i) for i in iters]

    def get(method, col):
        return [sub[(sub.method==method)&(sub.iters==i)][col].values[0] for i in iters]

    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    fig.suptitle("E2 – Iteration Count: original vs improved_v1 vs improved_v2  (GCD)",
                 fontsize=11, fontweight="bold")

    trio_bar(axes[0,0], ilabels,
             get("original","wns_delta_pct"),
             get("improved_v1","wns_delta_pct"),
             get("improved_v2","wns_delta_pct"),
             "WNS Δ%", "WNS Δ%")
    trio_bar(axes[0,1], ilabels,
             get("original","tns_delta_pct"),
             get("improved_v1","tns_delta_pct"),
             get("improved_v2","tns_delta_pct"),
             "TNS Δ%", "TNS Δ%")

    # runtime
    ort = [sub[(sub.method=="original")&(sub.iters==i)].runtime_ms.values[0]/1000 for i in iters]
    v1t = [sub[(sub.method=="improved_v1")&(sub.iters==i)].runtime_ms.values[0]/1000 for i in iters]
    v2t = [sub[(sub.method=="improved_v2")&(sub.iters==i)].runtime_ms.values[0]/1000 for i in iters]
    trio_bar(axes[0,2], ilabels, ort, v1t, v2t, "Runtime (s)", "seconds")
    axes[0,2].axhline(0, color="black", lw=0)  # suppress zero line for runtime

    # convergence line chart
    ax_c = axes[1,0]
    ax_c.plot(iters, get("original","wns_delta_pct"),    "o-",  color=C_ORIG, lw=2, label="original")
    ax_c.plot(iters, get("improved_v1","wns_delta_pct"), "s--", color=C_V1,   lw=2, label="improved_v1")
    ax_c.plot(iters, get("improved_v2","wns_delta_pct"), "D-.", color=C_V2,   lw=2, label="improved_v2")
    ax_c.axhline(0, color="black", lw=0.6, ls=":")
    ax_c.set_xlabel("iterations"); ax_c.set_ylabel("WNS Δ%")
    ax_c.set_title("WNS convergence curves", fontsize=9, fontweight="bold")
    ax_c.legend(fontsize=7); ax_c.grid(alpha=0.3)

    delta_bar(axes[1,1], ilabels,
              get("improved_v1","wns_delta_pct"),
              get("improved_v2","wns_delta_pct"),
              "WNS Δ% change: v2 − v1")

    delta_bar(axes[1,2], ilabels,
              get("improved_v1","tns_delta_pct"),
              get("improved_v2","tns_delta_pct"),
              "TNS Δ% change: v2 − v1")

    fig.tight_layout(); save(fig, "B_iterations")

# ══════════════════════════════════════════════════════════════════════════════
# FIG C: E3 Initial ops
# ══════════════════════════════════════════════════════════════════════════════
def figC_init_ops():
    print("\n[FigC] E3 init_ops …")
    sub = df[df.exp_group=="E3_init_ops"]
    ops = [3, 5, 10, 20]
    olabels = [str(o) for o in ops]

    def get(method, col):
        return [sub[(sub.method==method)&(sub.initial_ops==o)][col].values[0] for o in ops]

    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    fig.suptitle("E3 – Initial Ops: original vs improved_v1 vs improved_v2  (GCD)",
                 fontsize=11, fontweight="bold")

    trio_bar(axes[0,0], olabels,
             get("original","wns_delta_pct"),
             get("improved_v1","wns_delta_pct"),
             get("improved_v2","wns_delta_pct"),
             "WNS Δ%", "WNS Δ%")
    trio_bar(axes[0,1], olabels,
             get("original","tns_delta_pct"),
             get("improved_v1","tns_delta_pct"),
             get("improved_v2","tns_delta_pct"),
             "TNS Δ%", "TNS Δ%")
    delta_bar(axes[1,0], olabels,
              get("improved_v1","wns_delta_pct"),
              get("improved_v2","wns_delta_pct"),
              "WNS Δ% change: v2 − v1")
    delta_bar(axes[1,1], olabels,
              get("improved_v1","tns_delta_pct"),
              get("improved_v2","tns_delta_pct"),
              "TNS Δ% change: v2 − v1")

    fig.tight_layout(); save(fig, "C_init_ops")

# ══════════════════════════════════════════════════════════════════════════════
# FIG D: E4 Revert
# ══════════════════════════════════════════════════════════════════════════════
def figD_revert():
    print("\n[FigD] E4 revert …")
    sub = df[df.exp_group=="E4_revert"].copy()
    sub["rl"] = sub.revert_after.astype(str)
    reverts = ["none","5","10","20"]

    def get(method, col):
        return [sub[(sub.method==method)&(sub.rl==r)][col].values[0] for r in reverts]

    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    fig.suptitle("E4 – Revert Strategy: original vs improved_v1 vs improved_v2  (GCD)",
                 fontsize=11, fontweight="bold")

    trio_bar(axes[0,0], reverts,
             get("original","wns_delta_pct"),
             get("improved_v1","wns_delta_pct"),
             get("improved_v2","wns_delta_pct"),
             "WNS Δ%", "WNS Δ%")
    trio_bar(axes[0,1], reverts,
             get("original","tns_delta_pct"),
             get("improved_v1","tns_delta_pct"),
             get("improved_v2","tns_delta_pct"),
             "TNS Δ%", "TNS Δ%")
    delta_bar(axes[1,0], reverts,
              get("improved_v1","wns_delta_pct"),
              get("improved_v2","wns_delta_pct"),
              "WNS Δ% change: v2 − v1")
    delta_bar(axes[1,1], reverts,
              get("improved_v1","tns_delta_pct"),
              get("improved_v2","tns_delta_pct"),
              "TNS Δ% change: v2 − v1")

    for ax in axes.flat:
        ax.set_xlabel("revert_after")
    fig.tight_layout(); save(fig, "D_revert")

# ══════════════════════════════════════════════════════════════════════════════
# FIG E: E5 Corner
# ══════════════════════════════════════════════════════════════════════════════
def figE_corner():
    print("\n[FigE] E5 corner …")
    sub = df[df.exp_group=="E5_corner"]
    corners = ["fast","slow"]

    def get(method, col):
        return [sub[(sub.method==method)&(sub.corner==c)][col].values[0] for c in corners]

    fig, axes = plt.subplots(2, 2, figsize=(10, 9))
    fig.suptitle("E5 – Timing Corner: original vs improved_v1 vs improved_v2  (GCD)\n"
                 "SLOW CORNER: critical failure in BOTH versions",
                 fontsize=10, fontweight="bold", color="darkred")

    trio_bar(axes[0,0], corners,
             get("original","wns_delta_pct"),
             get("improved_v1","wns_delta_pct"),
             get("improved_v2","wns_delta_pct"),
             "WNS Δ%", "WNS Δ%")
    trio_bar(axes[0,1], corners,
             get("original","tns_delta_pct"),
             get("improved_v1","tns_delta_pct"),
             get("improved_v2","tns_delta_pct"),
             "TNS Δ%", "TNS Δ%")
    delta_bar(axes[1,0], corners,
              get("improved_v1","wns_delta_pct"),
              get("improved_v2","wns_delta_pct"),
              "WNS Δ% change: v2 − v1")
    delta_bar(axes[1,1], corners,
              get("improved_v1","tns_delta_pct"),
              get("improved_v2","tns_delta_pct"),
              "TNS Δ% change: v2 − v1")

    # add warning annotation on slow bars
    for ax in axes[0]:
        ax.annotate("⚠ UNFIXED", xy=(1, -50), xytext=(0.5, -60),
                    fontsize=9, color="red", fontweight="bold",
                    arrowprops=dict(arrowstyle="->", color="red"))
    fig.tight_layout(); save(fig, "E_corner")

# ══════════════════════════════════════════════════════════════════════════════
# FIG F: E6 Temperature mode — the biggest story
# ══════════════════════════════════════════════════════════════════════════════
def figF_temp():
    print("\n[FigF] E6 temp …")
    sub = df[df.exp_group=="E6_temp"]
    temp_order = ["auto","5","20","100","500"]
    orig_ref_wns = sub[sub.method=="original"].wns_delta_pct.mean()
    orig_ref_tns = sub[sub.method=="original"].tns_delta_pct.mean()

    def get(method, col):
        out = []
        for t in temp_order:
            rows = sub[(sub.method==method)&(sub.temp_mode==t)]
            out.append(rows[col].values[0] if len(rows) else np.nan)
        return out

    v1_wns = get("improved_v1","wns_delta_pct")
    v2_wns = get("improved_v2","wns_delta_pct")
    v1_tns = get("improved_v1","tns_delta_pct")
    v2_tns = get("improved_v2","tns_delta_pct")

    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    fig.suptitle("E6 – Temperature Mode: improved_v1 vs improved_v2  (GCD)\n"
                 "Fixed temps: v1 trapped at -113ps  →  v2 escapes to -45ps",
                 fontsize=10, fontweight="bold")

    # WNS side-by-side
    x = np.arange(len(temp_order)); w=0.35
    ax = axes[0,0]
    b1 = ax.bar(x-w/2, v1_wns, w, color=C_V1, alpha=ALPHA, label="improved_v1")
    b2 = ax.bar(x+w/2, v2_wns, w, color=C_V2, alpha=ALPHA, label="improved_v2")
    ax.axhline(orig_ref_wns, color=C_ORIG, lw=2, ls="--", label=f"original ({orig_ref_wns:.1f}%)")
    ax.axhline(0, color="black", lw=0.6, ls=":")
    ax.set_xticks(x); ax.set_xticklabels(temp_order, fontsize=8)
    ax.set_title("WNS Δ% by temp_mode", fontsize=9, fontweight="bold")
    ax.set_ylabel("WNS Δ%"); ax.legend(fontsize=7); ax.grid(axis="y", alpha=0.3)
    for b in list(b1)+list(b2):
        h = b.get_height()
        ax.text(b.get_x()+b.get_width()/2, h+0.5, f"{h:.1f}", ha="center", va="bottom", fontsize=7)

    # TNS side-by-side
    ax = axes[0,1]
    b1 = ax.bar(x-w/2, v1_tns, w, color=C_V1, alpha=ALPHA, label="improved_v1")
    b2 = ax.bar(x+w/2, v2_tns, w, color=C_V2, alpha=ALPHA, label="improved_v2")
    ax.axhline(orig_ref_tns, color=C_ORIG, lw=2, ls="--", label=f"original ({orig_ref_tns:.1f}%)")
    ax.axhline(0, color="black", lw=0.6, ls=":")
    ax.set_xticks(x); ax.set_xticklabels(temp_order, fontsize=8)
    ax.set_title("TNS Δ% by temp_mode", fontsize=9, fontweight="bold")
    ax.set_ylabel("TNS Δ%"); ax.legend(fontsize=7); ax.grid(axis="y", alpha=0.3)
    for b in list(b1)+list(b2):
        h = b.get_height()
        ax.text(b.get_x()+b.get_width()/2, h+0.5, f"{h:.1f}", ha="center", va="bottom", fontsize=7)

    delta_bar(axes[1,0], temp_order, v1_wns, v2_wns, "WNS Δ% change: v2 − v1")
    delta_bar(axes[1,1], temp_order, v1_tns, v2_tns, "TNS Δ% change: v2 − v1")

    fig.tight_layout(); save(fig, "F_temperature")

# ══════════════════════════════════════════════════════════════════════════════
# FIG G: Overall scorecard — wins/ties/losses v2 vs v1 vs original
# ══════════════════════════════════════════════════════════════════════════════
def figG_scorecard():
    print("\n[FigG] scorecard …")
    experiments = {
        "E1_seed":     ("seed",        [42,189,777,1234,9999]),
        "E2_iters":    ("iters",       [20,30,60,90,150]),
        "E3_init_ops": ("initial_ops", [3,5,10,20]),
        "E4_revert":   ("revert_after",["none","5","10","20"]),
        "E5_corner":   ("corner",      ["fast","slow"]),
    }

    cols = ["experiment", "v2_vs_v1_wins", "v2_vs_v1_losses", "v2_vs_v1_ties",
            "v2_vs_orig_wins", "v2_vs_orig_losses", "v2_vs_orig_ties"]
    rows = []
    for exp, (key, vals) in experiments.items():
        sub = df[df.exp_group==exp].copy()
        sub[key] = sub[key].astype(str)
        v2_v1_w = v2_v1_l = v2_v1_t = 0
        v2_or_w = v2_or_l = v2_or_t = 0
        for v in [str(x) for x in vals]:
            def wns(m): return sub[(sub.method==m)&(sub[key]==v)].wns_delta_pct.values
            o  = wns("original")
            v1 = wns("improved_v1")
            v2 = wns("improved_v2")
            if not (len(o) and len(v1) and len(v2)): continue
            d_21 = v2[0]-v1[0]
            if   d_21 > 0.5:  v2_v1_w += 1
            elif d_21 < -0.5: v2_v1_l += 1
            else:              v2_v1_t += 1
            d_2o = v2[0]-o[0]
            if   d_2o > 0.5:  v2_or_w += 1
            elif d_2o < -0.5: v2_or_l += 1
            else:              v2_or_t += 1
        rows.append([exp, v2_v1_w, v2_v1_l, v2_v1_t, v2_or_w, v2_or_l, v2_or_t])
    sc = pd.DataFrame(rows, columns=cols)
    print("\n", sc.to_string(index=False))

    fig, axes = plt.subplots(1,2, figsize=(13, 5))
    fig.suptitle("Scorecard (GCD)  —  WNS Δ% wins/losses", fontsize=11, fontweight="bold")
    exp_labels = [e.split("_")[1] for e in sc.experiment]

    for col_i, (title, w_col, l_col, t_col) in enumerate([
        ("improved_v2  vs  improved_v1", "v2_vs_v1_wins",  "v2_vs_v1_losses",  "v2_vs_v1_ties"),
        ("improved_v2  vs  original",    "v2_vs_orig_wins","v2_vs_orig_losses","v2_vs_orig_ties"),
    ]):
        ax = axes[col_i]
        x = np.arange(len(sc)); w = 0.25
        ax.bar(x-w,   sc[w_col], w, color="green",  alpha=0.8, label="v2 wins")
        ax.bar(x,     sc[t_col], w, color="gold",   alpha=0.8, label="tie")
        ax.bar(x+w,   sc[l_col], w, color="tomato", alpha=0.8, label="v2 loses")
        ax.set_xticks(x); ax.set_xticklabels(exp_labels, fontsize=9)
        ax.set_ylabel("# configs"); ax.set_title(title, fontsize=9, fontweight="bold")
        ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)

    fig.tight_layout(); save(fig, "G_scorecard")

# ══════════════════════════════════════════════════════════════════════════════
# FIG H: absolute final WNS — where do all three land?
# ══════════════════════════════════════════════════════════════════════════════
def figH_absolute():
    print("\n[FigH] absolute WNS …")
    sub = df[df.exp_group=="E1_seed"]
    seeds = [42, 189, 777, 1234, 9999]

    fig, ax = plt.subplots(figsize=(11, 5))
    x = np.arange(len(seeds)); w = 0.25
    ow = [sub[(sub.method=="original")   &(sub.seed==s)].final_wns_ps.values[0] for s in seeds]
    v1 = [sub[(sub.method=="improved_v1")&(sub.seed==s)].final_wns_ps.values[0] for s in seeds]
    v2 = [sub[(sub.method=="improved_v2")&(sub.seed==s)].final_wns_ps.values[0] for s in seeds]

    ax.bar(x-w,   ow, w, color=C_ORIG, alpha=ALPHA, label="original")
    ax.bar(x,     v1, w, color=C_V1,   alpha=ALPHA, label="improved_v1")
    ax.bar(x+w,   v2, w, color=C_V2,   alpha=ALPHA, label="improved_v2")
    bsl = sub.baseline_wns_ps.values[0]
    ax.axhline(bsl, color="black", lw=2, ls="--", label=f"baseline ({bsl:.0f}ps)")
    ax.axhline(0,   color="red",   lw=1, ls=":",  label="timing clean (0ps)")
    ax.set_xticks(x); ax.set_xticklabels([str(s) for s in seeds])
    ax.set_xlabel("seed"); ax.set_ylabel("Final WNS (ps)  [closer to 0 = better]")
    ax.set_title("E1 – Final absolute WNS (ps) across seeds  (GCD)",
                 fontsize=10, fontweight="bold")
    ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)
    # annotate seed 1234 fix
    idx = seeds.index(1234)
    ax.annotate("FIXED!\n-615→-81ps", xy=(idx, v2[idx]), xytext=(idx-0.8, -200),
                fontsize=8, color="green", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="green"))
    fig.tight_layout(); save(fig, "H_absolute_wns")

# ══════════════════════════════════════════════════════════════════════════════
# TEXT REPORT
# ══════════════════════════════════════════════════════════════════════════════
def text_report():
    print("\n" + "="*72)
    print("  DETAILED THREE-WAY TEXT REPORT  (GCD only)")
    print("="*72)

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
        sub[key] = sub[key].astype(str)
        print(f"\n{'─'*72}")
        print(f"  {exp}  (varying: {key})")
        print(f"{'─'*72}")
        hdr = f"  {'config':>8}  {'orig':>7}  {'v1':>7}  {'v2':>7}  {'v2-v1':>7}  {'v2-orig':>8}  {'status'}"
        print(hdr + "   [WNS Δ%]")
        print("  " + "-"*(len(hdr)-1))
        for v in [str(x) for x in vals]:
            ro = sub[(sub.method=="original")   &(sub[key]==v)].wns_delta_pct.values
            r1 = sub[(sub.method=="improved_v1")&(sub[key]==v)].wns_delta_pct.values
            r2 = sub[(sub.method=="improved_v2")&(sub[key]==v)].wns_delta_pct.values
            if not (len(ro) and len(r1) and len(r2)): continue
            o=ro[0]; a=r1[0]; b=r2[0]
            d21 = b-a; d2o = b-o
            # status tag
            if b > a+0.5 and b > o:   tag = "✓ v2 BEST"
            elif b > a+0.5:            tag = "↑ v2>v1"
            elif b < a-0.5 and b < o: tag = "✗ v2 WORST"
            elif b < a-0.5:            tag = "↓ v2<v1"
            elif b > o:                tag = "~ v2>orig"
            else:                      tag = "~ v2<orig"
            print(f"  {v:>8}  {o:>7.1f}  {a:>7.1f}  {b:>7.1f}  {d21:>+7.1f}  {d2o:>+8.1f}  {tag}")

    print(f"\n{'─'*72}")
    print("  E5_corner SLOW — same catastrophic failure in BOTH v1 and v2")
    print(f"  orig=+77.2%   v1=-50.7%   v2=-50.7%   delta=0.0   STATUS: UNFIXED")

# ══════════════════════════════════════════════════════════════════════════════
# FIG I: Runtime shift  (v1 vs v2 across experiments)
# ══════════════════════════════════════════════════════════════════════════════
def figI_runtime():
    print("\n[FigI] runtime shift …")
    sub_e2 = df[df.exp_group=="E2_iters"]
    iters = [20, 30, 60, 90, 150]

    ort = [sub_e2[(sub_e2.method=="original")   &(sub_e2.iters==i)].runtime_ms.values[0]/1000 for i in iters]
    v1t = [sub_e2[(sub_e2.method=="improved_v1")&(sub_e2.iters==i)].runtime_ms.values[0]/1000 for i in iters]
    v2t = [sub_e2[(sub_e2.method=="improved_v2")&(sub_e2.iters==i)].runtime_ms.values[0]/1000 for i in iters]

    fig, axes = plt.subplots(1,2, figsize=(13,5))
    fig.suptitle("Runtime Comparison (E2 – varying iters, GCD)",
                 fontsize=11, fontweight="bold")

    ax = axes[0]
    x = np.arange(len(iters)); w=0.25
    ax.bar(x-w,  ort, w, color=C_ORIG, alpha=ALPHA, label="original")
    ax.bar(x,    v1t, w, color=C_V1,   alpha=ALPHA, label="improved_v1")
    ax.bar(x+w,  v2t, w, color=C_V2,   alpha=ALPHA, label="improved_v2")
    ax.set_xticks(x); ax.set_xticklabels([str(i) for i in iters])
    ax.set_xlabel("iterations"); ax.set_ylabel("Runtime (s)")
    ax.set_title("Absolute runtime (s)", fontweight="bold")
    ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)

    # speedup v2 vs original
    ax2 = axes[1]
    spd_v1_orig = [o/v if v>0 else 1 for o,v in zip(ort,v1t)]
    spd_v2_orig = [o/v if v>0 else 1 for o,v in zip(ort,v2t)]
    ax2.plot(iters, spd_v1_orig, "s--", color=C_V1, lw=2, label="v1/original speedup")
    ax2.plot(iters, spd_v2_orig, "D-",  color=C_V2, lw=2, label="v2/original speedup")
    ax2.axhline(1.0, color="black", lw=0.8, ls=":")
    ax2.set_xlabel("iterations"); ax2.set_ylabel("speedup ratio (>1 = faster than original)")
    ax2.set_title("Runtime speedup vs original", fontweight="bold")
    ax2.legend(fontsize=8); ax2.grid(alpha=0.3)

    fig.tight_layout(); save(fig, "I_runtime")

# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("Generating three-way comparison analysis …")
    figA_seed()
    figB_iters()
    figC_init_ops()
    figD_revert()
    figE_corner()
    figF_temp()
    figG_scorecard()
    figH_absolute()
    figI_runtime()
    text_report()
    print(f"\nDone. All figures saved to: {OUT}")
