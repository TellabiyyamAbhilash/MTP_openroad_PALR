#!/usr/bin/env bash
# bench_annealingv2.sh — Rigorous SA parameter-sweep benchmark
#
# Compares resynth_annealing (original) vs resynth_improved_annealingv2
# across 7 experiment groups on GCD and AES (ASAP7 corner) designs.
#
# Experiments run:
#   E1  Seed sensitivity    — 5 seeds; measures variance / robustness
#   E2  Iteration budget    — 5 budgets; measures scaling with time
#   E3  Initial-ops size    — 4 values; measures starting-solution impact
#   E4  Revert-after tuning — 4 settings; measures early-exit benefit
#   E5  Timing corner       — fast vs slow; measures corner portability
#   E6  Temperature mode    — auto-calibrated vs 4 explicit T₀ values
#                             (improved-SA only; original is the reference)
#   E7  Stress matrix       — 5 seeds × 5 iter budgets full factorial
#                             (--full only; ~25 extra minutes)
#
# Usage:
#   ./bench_annealingv2.sh [OPTIONS]
#
# Options:
#   <openroad>      Path to OpenROAD binary (or set OPENROAD env var)
#   --quick         1 seed per OFAT group, skip E7  (~20 min)
#   --standard      3 seeds per OFAT group, skip E7  (~50 min) [default]
#   --full          3 seeds + E7 stress matrix       (~75 min)
#   --design gcd    Run GCD only
#   --design aes    Run AES only
#   --dry-run       Print all parameters without executing
#
# Output files (written to bench_results_TIMESTAMP/):
#   results.csv     — raw data: every trial + parsed metrics
#   summary.txt     — formatted tables + per-experiment win-rate analysis

set -euo pipefail

###############################################################################
# Configuration
###############################################################################
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENROAD="${OPENROAD:-}"
DRY_RUN=0
MODE="standard"   # quick | standard | full
DESIGNS=()        # populated after arg parse

BASE_SEED=42
BASE_ITERS=90
BASE_INIT_OPS=5
BASE_REVERT=none
BASE_CORNER=fast

SWEEP_SEEDS=(42 189 777 1234 9999)
SWEEP_ITERS=(20 30 60 90 150)
SWEEP_INIT_OPS=(3 5 10 20)
SWEEP_REVERT=(none 5 10 20)
SWEEP_CORNERS=(fast slow)
SWEEP_TEMPS=(auto 5 20 100 500)

STRESS_SEEDS=(42 189 777 1234 9999)
STRESS_ITERS=(20 30 60 90 150)

# Win tracking (per experiment group)
declare -A G_ORIG_WINS G_IMPR_WINS G_TIE G_TOTAL

# Set by run_trial on success
TRIAL_STATUS=""
TRIAL_BASELINE_WNS=""
TRIAL_BASELINE_TNS=""
TRIAL_FINAL_WNS=""
TRIAL_FINAL_TNS=""
TRIAL_RUNTIME_MS=""
TRIAL_WNS_PCT=""
TRIAL_TNS_PCT=""

RESULTS_DIR=""
CSV_FILE=""
SUMMARY_FILE=""

###############################################################################
# Argument parsing
###############################################################################
parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --quick)      MODE="quick";    shift ;;
      --standard)   MODE="standard"; shift ;;
      --full)       MODE="full";     shift ;;
      --design)     DESIGNS=("$2"); shift 2 ;;
      --design=*)   DESIGNS=("${1#*=}"); shift ;;
      --openroad)   OPENROAD="$2"; shift 2 ;;
      --openroad=*) OPENROAD="${1#*=}"; shift ;;
      --dry-run)    DRY_RUN=1; shift ;;
      -*)           echo "Unknown option: $1" >&2; exit 1 ;;
      *)            OPENROAD="$1"; shift ;;
    esac
  done

  if [[ ${#DESIGNS[@]} -eq 0 ]]; then
    DESIGNS=("gcd" "aes")
  fi

  if [[ -z "$OPENROAD" ]]; then
    for c in \
        "$SCRIPT_DIR/../../../build/bin/openroad" \
        "$(command -v openroad 2>/dev/null || true)"; do
      if [[ -n "$c" && -x "$c" ]]; then
        OPENROAD="$c"; break
      fi
    done
  fi

  if [[ $DRY_RUN -eq 0 && ( -z "$OPENROAD" || ! -x "$OPENROAD" ) ]]; then
    echo "ERROR: OpenROAD binary not found." >&2
    echo "       Pass path as first arg, use --openroad PATH, or set OPENROAD." >&2
    exit 1
  fi
}

###############################################################################
# Setup output directory
###############################################################################
setup_output() {
  local ts; ts=$(date +%Y%m%d_%H%M%S)
  RESULTS_DIR="${SCRIPT_DIR}/bench_results_${ts}"
  mkdir -p "$RESULTS_DIR"
  CSV_FILE="${RESULTS_DIR}/results.csv"
  SUMMARY_FILE="${RESULTS_DIR}/summary.txt"

  # CSV header
  printf '%s\n' \
    "exp_group,design,method,seed,iters,initial_ops,revert_after,corner,temp_mode,\
baseline_wns_ps,baseline_tns_ps,final_wns_ps,final_tns_ps,runtime_ms,\
wns_delta_pct,tns_delta_pct,status" \
    > "$CSV_FILE"

  echo "Benchmark results: $RESULTS_DIR"
  echo "OpenROAD: $OPENROAD"
  echo "Mode: $MODE  Designs: ${DESIGNS[*]}"
  echo ""
}

###############################################################################
# TCL script generator
###############################################################################
make_tcl() {
  local design="$1" method="$2" corner="$3" seed="$4" iters="$5"
  local initial_ops="$6" revert_after="$7" temp_mode="$8"

  local cmd cmd_args design_name
  local def spef verilog sdc
  cmd=$( [[ "$method" == "original" ]] && echo "resynth_annealing" \
                                       || echo "resynth_improved_annealingv2" )
  cmd_args="-corner ${corner} -seed ${seed} -iters ${iters} -initial_ops ${initial_ops}"
  [[ "$revert_after" != "none" ]] && cmd_args="${cmd_args} -revert_after ${revert_after}"
  [[ "$method" == "improved" && "$temp_mode" != "auto" ]] \
    && cmd_args="${cmd_args} -temp ${temp_mode}"

  design_name="$design"
  def="./${design}_final.def"
  verilog="./${design}_final.v"
  sdc="./${design}_final.sdc"
  spef="./${design}_final.spef"

  local tmp; tmp=$(mktemp "${SCRIPT_DIR}/bench_tmp_XXXXXXXX.tcl")

  cat > "$tmp" <<-TCLEOF
	source "helpers.tcl"
	define_corners fast slow
	foreach f {
	  ./asap7/asap7sc7p5t_AO_RVT_SS_nldm_211120.lib.gz
	  ./asap7/asap7sc7p5t_INVBUF_RVT_SS_nldm_220122.lib.gz
	  ./asap7/asap7sc7p5t_OA_RVT_SS_nldm_211120.lib.gz
	  ./asap7/asap7sc7p5t_SEQ_RVT_SS_nldm_220123.lib
	  ./asap7/asap7sc7p5t_SIMPLE_RVT_SS_nldm_211120.lib.gz
	} { read_liberty -corner slow \$f }
	foreach f {
	  ./asap7/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib.gz
	  ./asap7/asap7sc7p5t_INVBUF_RVT_FF_nldm_220122.lib.gz
	  ./asap7/asap7sc7p5t_OA_RVT_FF_nldm_211120.lib.gz
	  ./asap7/asap7sc7p5t_SEQ_RVT_FF_nldm_220123.lib
	  ./asap7/asap7sc7p5t_SIMPLE_RVT_FF_nldm_211120.lib.gz
	} { read_liberty -corner fast \$f }
	read_lef ./asap7/asap7_tech_1x_201209.lef
	read_lef ./asap7/asap7sc7p5t_28_R_1x_220121a.lef
	read_def ${def}
	read_verilog ${verilog}
	link_design ${design_name}
	read_sdc ${sdc}
	read_spef ${spef}
	puts "BASELINE"
	report_wns
	report_tns
	set t0 [clock milliseconds]
	${cmd} ${cmd_args}
	set elapsed [expr {[clock milliseconds] - \$t0}]
	puts "AFTER"
	report_wns
	report_tns
	puts "TIMING: \${elapsed} ms"
	TCLEOF

  echo "$tmp"
}

###############################################################################
# pct_change: (after - before) / |before| * 100  (positive = improvement)
###############################################################################
pct_change() {
  awk -v b="$1" -v a="$2" 'BEGIN{
    if (b == 0) { print "n/a"; exit }
    printf "%.1f", (a - b) / (-b) * 100
  }'
}

winner_of() {
  awk -v o="$1" -v i="$2" 'BEGIN{
    if      (i > o) print "IMPR"
    else if (o > i) print "ORIG"
    else            print "TIE"
  }'
}

###############################################################################
# run_trial — executes one OpenROAD run; sets TRIAL_* globals
###############################################################################
run_trial() {
  local exp_group="$1" design="$2" method="$3" seed="$4" iters="$5"
  local initial_ops="$6" revert_after="$7" corner="$8" temp_mode="$9"

  if [[ $DRY_RUN -eq 1 ]]; then
    echo "  [DRY-RUN] ${design}/${method} seed=${seed} iters=${iters}" \
         "init=${initial_ops} revert=${revert_after} corner=${corner} temp=${temp_mode}"
    TRIAL_STATUS="dry-run"
    TRIAL_BASELINE_WNS="n/a"; TRIAL_BASELINE_TNS="n/a"
    TRIAL_FINAL_WNS="n/a";    TRIAL_FINAL_TNS="n/a"
    TRIAL_RUNTIME_MS="0";     TRIAL_WNS_PCT="n/a"; TRIAL_TNS_PCT="n/a"
    return 0
  fi

  local tcl; tcl=$(make_tcl "$design" "$method" "$corner" "$seed" "$iters" \
                             "$initial_ops" "$revert_after" "$temp_mode")

  local output rc
  output=$(cd "$SCRIPT_DIR" && timeout 600 "$OPENROAD" -exit "$(basename "$tcl")" 2>&1) \
    && rc=0 || rc=$?
  rm -f "$tcl"

  if [[ $rc -ne 0 ]]; then
    TRIAL_STATUS="FAILED(rc=$rc)"
    TRIAL_BASELINE_WNS=""; TRIAL_BASELINE_TNS=""
    TRIAL_FINAL_WNS="";    TRIAL_FINAL_TNS=""
    TRIAL_RUNTIME_MS="";   TRIAL_WNS_PCT=""; TRIAL_TNS_PCT=""
    printf '%s\n' "${exp_group},${design},${method},${seed},${iters},${initial_ops},\
${revert_after},${corner},${temp_mode},,,,,,,,${TRIAL_STATUS}" >> "$CSV_FILE"
    return 1
  fi

  TRIAL_BASELINE_WNS=$(grep "^wns max" <<< "$output" | awk 'NR==1{print $3}')
  TRIAL_BASELINE_TNS=$(grep "^tns max" <<< "$output" | awk 'NR==1{print $3}')
  TRIAL_FINAL_WNS=$(grep    "^wns max" <<< "$output" | awk 'NR==2{print $3}')
  TRIAL_FINAL_TNS=$(grep    "^tns max" <<< "$output" | awk 'NR==2{print $3}')
  TRIAL_RUNTIME_MS=$(grep   "^TIMING:" <<< "$output" | awk '{print $2}')
  TRIAL_WNS_PCT=$(pct_change "$TRIAL_BASELINE_WNS" "$TRIAL_FINAL_WNS")
  TRIAL_TNS_PCT=$(pct_change "$TRIAL_BASELINE_TNS" "$TRIAL_FINAL_TNS")
  TRIAL_STATUS="ok"

  printf '%s\n' "${exp_group},${design},${method},${seed},${iters},${initial_ops},\
${revert_after},${corner},${temp_mode},${TRIAL_BASELINE_WNS},${TRIAL_BASELINE_TNS},\
${TRIAL_FINAL_WNS},${TRIAL_FINAL_TNS},${TRIAL_RUNTIME_MS},\
${TRIAL_WNS_PCT},${TRIAL_TNS_PCT},ok" >> "$CSV_FILE"
}

###############################################################################
# run_pair — runs original+improved for the same params; prints one table row
###############################################################################
# Globals written: updates G_ORIG_WINS / G_IMPR_WINS / G_TIE / G_TOTAL for $grp
run_pair() {
  local grp="$1" label="$2" design="$3" seed="$4" iters="$5"
  local initial_ops="$6" revert_after="$7" corner="$8"
  # $9 = temp_mode for improved (always "auto" for non-E6 experiments)
  local temp_mode="${9:-auto}"

  # Dry-run: just print what would execute
  if [[ $DRY_RUN -eq 1 ]]; then
    printf "  %-10s  orig(s=%s i=%s init=%s rv=%s c=%s)  impr(t=%s)\n" \
      "$label" "$seed" "$iters" "$initial_ops" "$revert_after" "$corner" "$temp_mode"
    return
  fi

  printf "  %-8s" "$label"

  run_trial "$grp" "$design" "original" \
    "$seed" "$iters" "$initial_ops" "$revert_after" "$corner" "n/a" || true
  local orig_wns="$TRIAL_FINAL_WNS" orig_rt="$TRIAL_RUNTIME_MS"
  local orig_pct="$TRIAL_WNS_PCT"   base_wns="$TRIAL_BASELINE_WNS"
  local orig_status="$TRIAL_STATUS"

  run_trial "$grp" "$design" "improved" \
    "$seed" "$iters" "$initial_ops" "$revert_after" "$corner" "$temp_mode" || true
  local impr_wns="$TRIAL_FINAL_WNS" impr_rt="$TRIAL_RUNTIME_MS"
  local impr_pct="$TRIAL_WNS_PCT"   impr_status="$TRIAL_STATUS"

  if [[ "$orig_status" != "ok" || "$impr_status" != "ok" ]]; then
    printf " [FAILED: orig=%s impr=%s]\n" "$orig_status" "$impr_status"
    return
  fi

  local w; w=$(winner_of "$orig_wns" "$impr_wns")
  [[ "$w" == "ORIG" ]] && G_ORIG_WINS[$grp]=$(( ${G_ORIG_WINS[$grp]:-0} + 1 ))
  [[ "$w" == "IMPR" ]] && G_IMPR_WINS[$grp]=$(( ${G_IMPR_WINS[$grp]:-0} + 1 ))
  [[ "$w" == "TIE"  ]] && G_TIE[$grp]=$(( ${G_TIE[$grp]:-0} + 1 ))
  G_TOTAL[$grp]=$(( ${G_TOTAL[$grp]:-0} + 1 ))

  local rt_o_s rt_i_s
  rt_o_s=$(awk -v ms="$orig_rt" 'BEGIN{printf "%.1fs", ms/1000}')
  rt_i_s=$(awk -v ms="$impr_rt" 'BEGIN{printf "%.1fs", ms/1000}')

  # Marker for winner
  local mark_o=" " mark_i=" "
  [[ "$w" == "ORIG" ]] && mark_o="*"
  [[ "$w" == "IMPR" ]] && mark_i="*"

  printf " %9s  %9s %s%-7s  %9s %s%-7s  %6s %6s  %s\n" \
    "$base_wns" \
    "$orig_wns" "$mark_o" "${orig_pct}%" \
    "$impr_wns" "$mark_i" "${impr_pct}%" \
    "$rt_o_s" "$rt_i_s" \
    "$w"
}

###############################################################################
# Print helpers
###############################################################################
sep_heavy() { printf '  %s\n' "$(printf '═%.0s' {1..88})"; }
sep_light() { printf '  %s\n' "$(printf '─%.0s' {1..88})"; }

print_table_header() {
  sep_light
  printf "  %-8s %9s  %9s %-8s  %9s %-8s  %6s %6s  %s\n" \
    "Param" "Base-WNS" "Orig-WNS" "Orig-Δ%" \
    "Impr-WNS" "Impr-Δ%" "Rt-Orig" "Rt-Impr" "Winner"
  sep_light
}

print_experiment_header() {
  local num="$1" name="$2" fixed="$3"
  echo ""
  sep_heavy
  printf "  EXPERIMENT %s — %s\n" "$num" "$name"
  printf "  Fixed: %s\n" "$fixed"
  sep_heavy
}

print_design_subheader() {
  printf "\n  DESIGN: %s\n" "${1^^}"
}

print_group_summary() {
  local grp="$1"
  local o="${G_ORIG_WINS[$grp]:-0}"
  local i="${G_IMPR_WINS[$grp]:-0}"
  local t="${G_TIE[$grp]:-0}"
  local n="${G_TOTAL[$grp]:-0}"
  sep_light
  printf "  Win tally  orig=%d  impr=%d  tie=%d  (of %d pairs)\n" "$o" "$i" "$t" "$n"
}

###############################################################################
# E1 — Seed sensitivity
###############################################################################
run_e1() {
  local ofat_seeds=("${SWEEP_SEEDS[@]}")
  print_experiment_header "1/7" "SEED SENSITIVITY" \
    "iters=${BASE_ITERS}  initial_ops=${BASE_INIT_OPS}  revert_after=${BASE_REVERT}  corner=${BASE_CORNER}"

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for seed in "${ofat_seeds[@]}"; do
      run_pair "E1_seed" "$seed" "$design" \
        "$seed" "$BASE_ITERS" "$BASE_INIT_OPS" "$BASE_REVERT" "$BASE_CORNER"
    done
    print_group_summary "E1_seed"
  done
}

###############################################################################
# E2 — Iteration budget
###############################################################################
run_e2() {
  local seeds
  [[ "$MODE" == "quick" ]] && seeds=("$BASE_SEED") || seeds=(42 189 777)

  print_experiment_header "2/7" "ITERATION BUDGET" \
    "seed(s)=${seeds[*]}  initial_ops=${BASE_INIT_OPS}  revert_after=${BASE_REVERT}  corner=${BASE_CORNER}"

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for iters in "${SWEEP_ITERS[@]}"; do
      for seed in "${seeds[@]}"; do
        local label="${iters}i/s${seed}"
        [[ ${#seeds[@]} -eq 1 ]] && label="${iters}"
        run_pair "E2_iters" "$label" "$design" \
          "$seed" "$iters" "$BASE_INIT_OPS" "$BASE_REVERT" "$BASE_CORNER"
      done
    done
    print_group_summary "E2_iters"
  done
}

###############################################################################
# E3 — Initial-ops size
###############################################################################
run_e3() {
  local seeds
  [[ "$MODE" == "quick" ]] && seeds=("$BASE_SEED") || seeds=(42 189 777)

  print_experiment_header "3/7" "INITIAL-OPS SIZE" \
    "seed(s)=${seeds[*]}  iters=${BASE_ITERS}  revert_after=${BASE_REVERT}  corner=${BASE_CORNER}"

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for init_ops in "${SWEEP_INIT_OPS[@]}"; do
      for seed in "${seeds[@]}"; do
        local label="${init_ops}ops/s${seed}"
        [[ ${#seeds[@]} -eq 1 ]] && label="${init_ops}"
        run_pair "E3_init_ops" "$label" "$design" \
          "$seed" "$BASE_ITERS" "$init_ops" "$BASE_REVERT" "$BASE_CORNER"
      done
    done
    print_group_summary "E3_init_ops"
  done
}

###############################################################################
# E4 — Revert-after tuning
###############################################################################
run_e4() {
  local seeds
  [[ "$MODE" == "quick" ]] && seeds=("$BASE_SEED") || seeds=(42 189 777)

  print_experiment_header "4/7" "REVERT-AFTER TUNING" \
    "seed(s)=${seeds[*]}  iters=${BASE_ITERS}  initial_ops=${BASE_INIT_OPS}  corner=${BASE_CORNER}"

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for revert in "${SWEEP_REVERT[@]}"; do
      for seed in "${seeds[@]}"; do
        local label="rv${revert}/s${seed}"
        [[ ${#seeds[@]} -eq 1 ]] && label="${revert}"
        run_pair "E4_revert" "$label" "$design" \
          "$seed" "$BASE_ITERS" "$BASE_INIT_OPS" "$revert" "$BASE_CORNER"
      done
    done
    print_group_summary "E4_revert"
  done
}

###############################################################################
# E5 — Timing corner
###############################################################################
run_e5() {
  local seeds
  [[ "$MODE" == "quick" ]] && seeds=("$BASE_SEED") || seeds=(42 189 777)

  print_experiment_header "5/7" "TIMING CORNER" \
    "seed(s)=${seeds[*]}  iters=${BASE_ITERS}  initial_ops=${BASE_INIT_OPS}  revert_after=${BASE_REVERT}"

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for corner in "${SWEEP_CORNERS[@]}"; do
      for seed in "${seeds[@]}"; do
        local label="${corner}/s${seed}"
        [[ ${#seeds[@]} -eq 1 ]] && label="${corner}"
        run_pair "E5_corner" "$label" "$design" \
          "$seed" "$BASE_ITERS" "$BASE_INIT_OPS" "$BASE_REVERT" "$corner"
      done
    done
    print_group_summary "E5_corner"
  done
}

###############################################################################
# E6 — Temperature mode (improved-SA only)
# Runs original as a fixed reference, then improved at each T₀ value.
###############################################################################
run_e6() {
  local seeds
  [[ "$MODE" == "quick" ]] && seeds=("$BASE_SEED") || seeds=(42 189 777)

  print_experiment_header "6/7" "TEMPERATURE MODE (improved-SA only)" \
    "seed(s)=${seeds[*]}  iters=${BASE_ITERS}  initial_ops=${BASE_INIT_OPS}  revert_after=${BASE_REVERT}  corner=${BASE_CORNER}"
  echo "  Note: Orig column = original SA (not affected by -temp)."
  echo "        Impr column = improved SA at the given T₀."

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for temp in "${SWEEP_TEMPS[@]}"; do
      for seed in "${seeds[@]}"; do
        local label="${temp}/s${seed}"
        [[ ${#seeds[@]} -eq 1 ]] && label="${temp}"
        run_pair "E6_temp" "$label" "$design" \
          "$seed" "$BASE_ITERS" "$BASE_INIT_OPS" "$BASE_REVERT" "$BASE_CORNER" "$temp"
      done
    done
    print_group_summary "E6_temp"
  done
}

###############################################################################
# E7 — Stress matrix: all seeds × all iter budgets
###############################################################################
run_e7() {
  print_experiment_header "7/7" "STRESS MATRIX (${#STRESS_SEEDS[@]} seeds × ${#STRESS_ITERS[@]} iter budgets)" \
    "initial_ops=${BASE_INIT_OPS}  revert_after=${BASE_REVERT}  corner=${BASE_CORNER}"
  echo "  Table shows (seed,iters) pairs. Winner column: I=improved O=original T=tie."

  for design in "${DESIGNS[@]}"; do
    print_design_subheader "$design"
    print_table_header
    for seed in "${STRESS_SEEDS[@]}"; do
      for iters in "${STRESS_ITERS[@]}"; do
        local label="s${seed}/i${iters}"
        run_pair "E7_stress" "$label" "$design" \
          "$seed" "$iters" "$BASE_INIT_OPS" "$BASE_REVERT" "$BASE_CORNER"
      done
    done
    print_group_summary "E7_stress"
  done
}

###############################################################################
# Final summary: aggregate win rates across all experiments
###############################################################################
print_final_summary() {
  echo ""
  sep_heavy
  printf "  FINAL SUMMARY — win rates per experiment (improved beats original)\n"
  sep_heavy
  printf "  %-16s  %7s  %7s  %5s  %7s  %s\n" \
    "Experiment" "Orig-W" "Impr-W" "Tie" "Total" "Impr-Win%"
  sep_light

  local total_o=0 total_i=0 total_t=0 total_n=0
  for grp in E1_seed E2_iters E3_init_ops E4_revert E5_corner E6_temp E7_stress; do
    local o="${G_ORIG_WINS[$grp]:-0}"
    local i="${G_IMPR_WINS[$grp]:-0}"
    local t="${G_TIE[$grp]:-0}"
    local n="${G_TOTAL[$grp]:-0}"
    [[ $n -eq 0 ]] && continue
    local pct; pct=$(awk -v i="$i" -v n="$n" 'BEGIN{printf "%.0f%%", 100*i/n}')
    printf "  %-16s  %7d  %7d  %5d  %7d  %s\n" "$grp" "$o" "$i" "$t" "$n" "$pct"
    total_o=$(( total_o + o ))
    total_i=$(( total_i + i ))
    total_t=$(( total_t + t ))
    total_n=$(( total_n + n ))
  done

  if [[ $total_n -gt 0 ]]; then
    sep_light
    local overall_pct; overall_pct=$(awk -v i="$total_i" -v n="$total_n" \
      'BEGIN{printf "%.0f%%", 100*i/n}')
    printf "  %-16s  %7d  %7d  %5d  %7d  %s\n" \
      "OVERALL" "$total_o" "$total_i" "$total_t" "$total_n" "$overall_pct"
    sep_heavy
    echo ""
    if [[ $total_i -gt $total_o ]]; then
      echo "  VERDICT: improved SA wins overall (${total_i}/${total_n} pairs, ${overall_pct})"
    elif [[ $total_o -gt $total_i ]]; then
      echo "  VERDICT: original SA wins overall (${total_o}/${total_n} pairs)"
    else
      echo "  VERDICT: methods tied overall"
    fi
  fi

  echo ""
  echo "  Raw CSV data: $CSV_FILE"
  echo "  Run:"
  echo "    awk -F, 'NR>1 && \$3==\"improved\" && \$17==\"ok\"{sum+=\$15; n++}"
  echo "         END{printf \"Mean WNS delta: %.1f%%\\n\", sum/n}' $CSV_FILE"
  echo "  for average WNS improvement across all improved-SA trials."
  echo ""
}

###############################################################################
# Estimate and print run count before starting
###############################################################################
estimate_runs() {
  local n_designs="${#DESIGNS[@]}"
  local e1=$(( 5 * 2 * n_designs ))

  local n_seeds
  [[ "$MODE" == "quick" ]] && n_seeds=1 || n_seeds=3

  local e2=$(( 5 * n_seeds * 2 * n_designs ))
  local e3=$(( 4 * n_seeds * 2 * n_designs ))
  local e4=$(( 4 * n_seeds * 2 * n_designs ))
  local e5=$(( 2 * n_seeds * 2 * n_designs ))
  local e6=$(( 5 * n_seeds * 2 * n_designs ))
  local e7=0
  [[ "$MODE" == "full" ]] && e7=$(( 25 * 2 * n_designs ))

  local total=$(( e1 + e2 + e3 + e4 + e5 + e6 + e7 ))
  local mins_gcd=$(( total * 5 / 60 ))
  local mins_aes=$(( total * 20 / 60 ))

  echo "Planned runs: ${total}"
  echo "Estimated time: ~${mins_gcd}-${mins_aes} min"
  echo "  (E1=${e1}  E2=${e2}  E3=${e3}  E4=${e4}  E5=${e5}  E6=${e6}  E7=${e7})"
  echo ""
}

###############################################################################
# Main
###############################################################################
main() {
  parse_args "$@"
  setup_output
  estimate_runs

  run_e1
  run_e2
  run_e3
  run_e4
  run_e5
  run_e6
  [[ "$MODE" == "full" ]] && run_e7

  print_final_summary

  # Mirror final summary to file
  {
    echo "Benchmark completed: $(date)"
    echo "OpenROAD: $OPENROAD"
    echo "Mode: $MODE  Designs: ${DESIGNS[*]}"
    echo ""
    echo "See results.csv for all raw data."
  } >> "$SUMMARY_FILE"
}

main "$@"
