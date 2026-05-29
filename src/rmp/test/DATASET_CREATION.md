# Creating a Valid Test Dataset for rmp SA Resynthesis

## The Core Problem (Why UART Failed)

The `resynth_annealing` SA loop works by:
1. Extracting a timing-violated logic cone
2. Converting it to an AIG (And-Inverter Graph) via ABC
3. Applying GIA synthesis rewrites (rewrite, refactor, balance)
4. Re-mapping the AIG back to ASAP7 cells using GENLIB (Liberty-calibrated delays)
5. Inserting the new cells and measuring WNS/TNS improvement

For this to improve timing, **two things must be simultaneously true**:

```
Condition A:  budget  ≥  aig_depth × min_gate_delay
              (ABC can implement the cone within the timing budget)

Condition B:  the cone has redundant logic levels
              (ABC's synthesis transforms can actually reduce the depth)
```

The UART post-PnR design fails **both** conditions:
- AIG depth = 16, budget allows only 2 gate levels → Condition A fails
- rsz already sized every gate with real SPEF parasitics → Condition B fails
- Result: 100% of SA candidates rejected by hard WNS guard, zero Metropolis tests run

---

## The Right Design Stage: Post-Placement + CTS + Global Route (No SPEF)

### Why this stage works

| Property | Post-PnR (UART, bad) | Post-GR, pre-detail-route (good) |
|---|---|---|
| Parasitic model (baseline) | SPEF (real, pessimistic) | Estimated wire RC (set_wire_rc) |
| Parasitic model (ABC remapped) | Steiner estimates (optimistic) | Estimated wire RC (same) |
| Comparison fairness | ❌ Apples vs oranges | ✓ Same ruler for both |
| Timing budget | Small (47–52 ps) | Larger (150–300 ps typical) |
| Budget achievable? | ❌ AIG 16 levels, budget=2 | ✓ AIG 5–8 levels, budget=8–12 |
| rsz has maxed out? | ✓ Yes (SPEF-calibrated) | ❌ Not yet — room to restructure |

At post-GR stage, **no SPEF exists**. Both the baseline and the SA-remapped
candidates are measured with `set_wire_rc` estimated parasitics — the same
model, so the comparison is fair. The SA log will show `ACHIEVABLE` instead of
`UNACHIEVABLE (8x more levels)`.

### What "combinational improvement" means here

The timing violation must come from **too many logic levels in combinational
logic**, not from wire delay or technology limits. Specifically:

- The critical path traverses a chain of gates that is **structurally deeper
  than necessary** for the boolean function being computed
- `rsz` cannot fix this because rsz only **resizes and buffers** — it cannot
  change the number of logic levels
- ABC **can** fix this because it reconstructs the boolean function as an AIG
  and finds an equivalent implementation with fewer levels

---

## How to Create the Dataset: The Techmap Unoptimization Approach

The idea is to synthesize the RTL with a **restricted cell library** (NAND2 +
INV only, no complex cells) so that logic functions requiring 3 levels with
complex cells (NAND4, AOI21) instead use 5–8 levels of NAND2 chains. rsz
cannot undo this (it cannot replace `NAND2(NAND2(a,b), NAND2(c,d))` with
`NAND4(a,b,c,d)` — that is a logic transformation, not sizing). ABC can undo
it by converting to AIG and remapping with the full ASAP7 GENLIB.

### Step 1: Choose a suitable RTL design

Good candidates have naturally deep combinational logic:
- **AES S-box / round function**: Already in rmp test as `aes_asap7.v`. Contains
  wide XOR trees and GF multiplications with natural depth 6–12 levels.
- **SHA-256 compression function**: Deep carry chains and bitwise operations.
- **32-bit multiplier (Wallace tree)**: If synthesized naively, produces deep
  carry chains that ABC can restructure to carry-lookahead.
- **ISCAS85 benchmarks** (c5315, c7552): Standard combinational circuits with
  known logic depth, freely available.

The AES design (`aes_asap7.v`) is the fastest to use since it is already in
the rmp test directory with matching ASAP7 Liberty and LEF files.

### Step 2: Synthesize with NAND2/INV-only mapping (Yosys)

```bash
# Requires: yosys in PATH, ASAP7 Liberty file
# Result: gate-level netlist using ONLY NAND2 + INV — more levels than needed

yosys << 'EOF'
read_verilog aes_asap7.v
hierarchy -check -top aes_cipher_top
synth -top aes_cipher_top -nofsm -noabc -noshare
# Technology map to NAND2/INV only — no complex cells
# This forces many extra logic levels that ABC can later collapse
abc -liberty asap7_nand2inv_only.lib -D 750 -g cmos2
# -g cmos2 restricts ABC's mapper to NAND2 + INV only
dfflibmap -liberty asap7_nand2inv_only.lib
write_verilog aes_unopt.v
EOF
```

What `-g cmos2` does in Yosys's ABC:
- `cmos2` = NAND2, NOR2, INV only (no NAND3, NAND4, AOI21, OAI211, etc.)
- A 4-input AND function normally maps to NAND4+INV = 2 levels
- With cmos2 it maps as: NAND2(a,b)→t1, NAND2(c,d)→t2, NAND2(t1,t2)→t3,
  INV(t3)→out = 4 levels
- A typical AES S-box goes from ~8 levels (optimized) to ~14–18 levels (cmos2)
- ABC with full ASAP7 GENLIB can restructure back to ~8 levels → real WNS gain

**Creating `asap7_nand2inv_only.lib`**: Extract just the NAND2 and INV cells
from the ASAP7 SS Liberty file. Keep only:
- `INVx1_ASAP7_75t_R` (or similar INV cell)
- `NAND2x1_ASAP7_75t_R` (or similar NAND2 cell)

All other cells (`AND2`, `NAND3`, `NAND4`, `AOI21`, `OAI21`, etc.) must be
removed so Yosys is forced to build everything from NAND2 and INV.

### Step 3: Run OpenROAD PnR flow — STOP before detail routing

```tcl
# OpenROAD Tcl flow script: run_to_global_route.tcl
# Goal: produce a placed+CTS+globally-routed DEF with timing violations
# that come from logic depth, not wire delay.

# ---- Setup ----
define_corners fast slow
read_liberty -corner slow ./asap7/asap7sc7p5t_AO_RVT_SS_nldm_211120.lib.gz
read_liberty -corner slow ./asap7/asap7sc7p5t_INVBUF_RVT_SS_nldm_220122.lib.gz
read_liberty -corner slow ./asap7/asap7sc7p5t_OA_RVT_SS_nldm_211120.lib.gz
read_liberty -corner slow ./asap7/asap7sc7p5t_SEQ_RVT_SS_nldm_220123.lib
read_liberty -corner slow ./asap7/asap7sc7p5t_SIMPLE_RVT_SS_nldm_211120.lib.gz
read_liberty -corner fast ./asap7/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib.gz
read_liberty -corner fast ./asap7/asap7sc7p5t_INVBUF_RVT_FF_nldm_220122.lib.gz
read_liberty -corner fast ./asap7/asap7sc7p5t_OA_RVT_FF_nldm_211120.lib.gz
read_liberty -corner fast ./asap7/asap7sc7p5t_SEQ_RVT_FF_nldm_220123.lib
read_liberty -corner fast ./asap7/asap7sc7p5t_SIMPLE_RVT_FF_nldm_211120.lib.gz

read_lef ./asap7/asap7_tech_1x_201209.lef
read_lef ./asap7/asap7sc7p5t_28_R_1x_220121a.lef

# Read the NAND2-only synthesized netlist
read_verilog aes_unopt.v
link_design aes_cipher_top
read_sdc aes_asap7.sdc   # same timing constraints as the optimized version

# ---- Floorplan ----
initialize_floorplan -die_area {0 0 60.64 60.64} \
                     -core_area {2 2 58.64 58.64} \
                     -site asap7sc7p5t

# ---- Placement ----
global_placement -timing_driven
legalize_placement
detailed_placement

# ---- CTS ----
clock_tree_synthesis -root_buf BUFx4_ASAP7_75t_R \
                     -buf_list {BUFx2_ASAP7_75t_R BUFx4_ASAP7_75t_R}
legalize_placement

# ---- Estimate wire RC BEFORE routing — CRITICAL ----
# This sets the parasitic model used by both the baseline timing measurement
# and by rmp's SA evaluation. Using the same model for both = fair comparison.
set_wire_rc -signal \
    -resistance 1.3340e-1 \
    -capacitance 8.6000e-2

# ---- Global Routing ----
global_route -guide_file aes_route.guide
estimate_parasitics -global_routing

# STOP HERE — do NOT run detail_route or write_spef

# Verify timing violations exist and are from logic depth (not wire delay)
report_wns
report_tns
report_checks -path_delay max -fields {slew cap input_pin} -digits 4

# Save the design at this stage
write_def aes_unopt_post_gr.def
write_verilog aes_unopt_post_gr.v
write_sdc aes_unopt_post_gr.sdc
```

### Step 4: Verify the dataset is correct before using it with SA

```tcl
# verify_dataset.tcl
# Run this after loading aes_unopt_post_gr.def to confirm SA preconditions

# Enable SA diagnostic logging
set_debug_level RMP sa_eval 1
set_debug_level RMP annealing 1

# Run SA on a small percentage for 10 iterations to inspect the logs
# The key log line to check:
#   GENLIB timing: ... budget=XXX  max_gate_levels_in_budget=Y  aig_depth=Z  ACHIEVABLE
# If you see ACHIEVABLE → the dataset is valid for SA testing
# If you see UNACHIEVABLE → the timing constraint is too tight or logic too deep

set_wire_rc -signal -resistance 1.3340e-1 -capacitance 8.6000e-2
resynth_annealing -percentage 10 -corner slow -seed 50 -iters 10
```

**Green flags in the log (dataset is good):**
```
[DEBUG RMP-sa_eval] GENLIB timing: ... budget=187.4  max_gate_levels_in_budget=7  aig_depth=5  ACHIEVABLE
[DEBUG RMP-annealing] New best: composite=...
```

**Red flags (dataset needs adjustment):**
```
[DEBUG RMP-sa_eval] GENLIB timing: ... UNACHIEVABLE (AIG needs 8x more levels...)
[DEBUG RMP-annealing] Rejecting catastrophic WNS regression: ...  (every iteration)
```

---

## Adjusting the Dataset If Preconditions Are Not Met

### If UNACHIEVABLE appears for every cone

The timing constraint (SDC) is too tight relative to the logic depth. Options:

1. **Relax the clock period** in the SDC:
   ```tcl
   # Change: create_clock ... -period 0.75   (750 ps)
   # To:     create_clock ... -period 1.00   (1000 ps)
   ```
   A longer period increases the required time → larger budget → more gate levels fit.

2. **Use a smaller percentage** so SA selects cones with fewer inputs/levels:
   ```bash
   PERCENTAGES="2 5" ./uart_bench_routed_qor.sh
   ```

3. **Use a shallower benchmark**: Instead of AES (deep GF arithmetic), try a
   simpler design like `gcd` or a 16-bit adder where the NAND2-only overhead
   adds 3–4 levels instead of 8–10.

### If SA still finds no improvement even with ACHIEVABLE cones

The GIA synthesis operations (rewrite, refactor, balance) may not be the right
transforms for this logic structure. Check:
```bash
# In the log, look for these SA decision lines:
grep "Accepting worse\|New best\|Rejecting worse" qor_seed50_*.log | head -20
```
If you see `Accepting worse` and `New best` lines, SA is exploring — it is working.
If you only see `Rejecting catastrophic` — the dataset is still too tight.

---

## Using the Existing AES Design as a Starting Point

The rmp test directory already has `aes_750_300.def` (placed design, 750ps target)
and `aes_750_400.def` (750ps target, 400ps slack). These may be usable without
the Yosys step if they have timing violations that come from logic depth.

Quick check:
```tcl
# Load the existing placed AES design
read_verilog aes_750_300.v   # or aes_asap7.v
link_design aes_cipher_top
read_def aes_750_300.def
read_sdc aes_asap7.sdc

set_wire_rc -signal -resistance 1.3340e-1 -capacitance 8.6000e-2
set_debug_level RMP sa_eval 1
resynth_annealing -percentage 10 -corner slow -seed 50 -iters 5
# Check log for ACHIEVABLE vs UNACHIEVABLE
```

If this shows ACHIEVABLE, you can skip the Yosys step entirely and use the
existing AES placed design as the test input — it is already in the right format
(DEF + verilog + SDC, no SPEF).

---

## Summary Checklist Before Running SA

```
[ ] Design is at post-placement (or post-GR) stage — NOT post-detail-route
[ ] NO read_spef call — use set_wire_rc with estimated values
[ ] set_wire_rc is called BEFORE resynth_annealing (not after)
[ ] Timing violations exist (WNS < 0) — SA has something to improve
[ ] SA log shows ACHIEVABLE for at least some cones (budget ≥ aig_depth × 25 ps)
[ ] The violation comes from logic depth (deep AIG), not wire delay or hold
[ ] DEBUG_LEVEL=1 is enabled for the first run to inspect ACHIEVABLE/UNACHIEVABLE
```

---

## What to Expect When the Dataset Is Correct

With a properly constructed dataset you should see in the SA log:

```
[DEBUG RMP-sa_eval] AIG cone: depth=6  nodes=48  inputs=38  outputs=12
[DEBUG RMP-sa_eval] GENLIB timing: inv_delay=18.11  min_2input_delay=25.14
                    budget=187.4  max_gate_levels_in_budget=7  aig_depth=6  ACHIEVABLE
[DEBUG RMP-annealing] current composite=-1.2e-9, new=-9.8e-10 (WNS -1.1e-10), accepting
[DEBUG RMP-annealing] New best: composite=-9.8e-10, WNS=-1.1e-10, ...
[INFO  RMP-0055] Simulated annealing complete. Best composite=-9.8e-10 ...
```

And in the final result:
```
WNS  -180.4 ps  ->  -142.7 ps    delta = +37.7 ps   IMPROVED
TNS  -8241.3 ps ->  -6980.1 ps   delta = +1261.2 ps  IMPROVED
SA changed netlist: YES
```

This is the proof that the SA implementation is working correctly — it just
needs the right design stage (no SPEF, estimated parasitics, logic-depth
violations) to show real improvement.
