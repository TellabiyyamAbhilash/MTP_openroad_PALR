#!/usr/bin/env bash
# Compares original resynth_annealing vs resynth_improved_annealingv2.
# Both use identical parameters: seed=42, iters=90, corner=fast.
# Usage: ./compare_annealingv2.sh [path/to/openroad]

set -euo pipefail

OPENROAD="${1:-/home/t-abhilash/Desktop/openRoad/OpenROAD/build/bin/openroad}"
DIR="$(cd "$(dirname "$0")" && pwd)"
SEP="$(printf '%-60s' '' | tr ' ' '-')"

# ── helpers ──────────────────────────────────────────────────────────────────
extract_wns() { grep "^wns max" <<< "$1" | awk 'NR=='"$2"'{print $3}'; }
extract_tns() { grep "^tns max" <<< "$1" | awk 'NR=='"$2"'{print $3}'; }
extract_ms()  { grep "^TIMING:"  <<< "$1" | awk '{print $2}'; }

pct_change() {
  # $1=before $2=after; positive = improvement (less negative slack)
  awk -v b="$1" -v a="$2" 'BEGIN{
    if (b==0) { print "n/a"; exit }
    printf "%.1f%%\n", (a - b) / (-b) * 100
  }'
}

run_design() {
  local design="$1"
  local orig_script="$2"
  local impr_script="$3"

  echo
  echo "═══ ${design} (seed=42  iters=90  corner=fast) ═══"
  echo

  printf "  Running original annealing ... "
  orig_out=$("$OPENROAD" -exit "$DIR/$orig_script" 2>&1)
  echo "done"

  printf "  Running improved annealing v2 ... "
  impr_out=$("$OPENROAD" -exit "$DIR/$impr_script" 2>&1)
  echo "done"

  # Extract metrics (line 1 = BASELINE, line 2 = AFTER)
  baseline_wns=$(extract_wns "$orig_out" 1)
  baseline_tns=$(extract_tns "$orig_out" 1)

  orig_wns=$(extract_wns "$orig_out" 2)
  orig_tns=$(extract_tns "$orig_out" 2)
  orig_ms=$(extract_ms  "$orig_out")

  impr_wns=$(extract_wns "$impr_out" 2)
  impr_tns=$(extract_tns "$impr_out" 2)
  impr_ms=$(extract_ms  "$impr_out")

  orig_wns_pct=$(pct_change "$baseline_wns" "$orig_wns")
  impr_wns_pct=$(pct_change "$baseline_wns" "$impr_wns")
  orig_tns_pct=$(pct_change "$baseline_tns" "$orig_tns")
  impr_tns_pct=$(pct_change "$baseline_tns" "$impr_tns")

  printf "  %-22s %14s %14s %14s\n" "Metric"       "Baseline"    "Original SA" "Improved SA"
  printf "  %-22s %14s %14s %14s\n" "$(printf '%0.s-' {1..22})" \
         "$(printf '%0.s-' {1..14})" "$(printf '%0.s-' {1..14})" "$(printf '%0.s-' {1..14})"
  printf "  %-22s %14s %14s %14s\n" "WNS (ps)"     "$baseline_wns"  "$orig_wns"  "$impr_wns"
  printf "  %-22s %14s %14s %14s\n" "WNS improvement"   "-"         "$orig_wns_pct"  "$impr_wns_pct"
  printf "  %-22s %14s %14s %14s\n" "TNS (ps)"     "$baseline_tns"  "$orig_tns"  "$impr_tns"
  printf "  %-22s %14s %14s %14s\n" "TNS improvement"   "-"         "$orig_tns_pct"  "$impr_tns_pct"
  printf "  %-22s %14s %14s %14s\n" "Runtime (ms)" "-"             "$orig_ms"   "$impr_ms"
}

run_design "GCD"  gcd_orig_timing.tcl  gcd_improvedv2_timing.tcl
run_design "AES"  aes_orig_timing.tcl  aes_improvedv2_timing.tcl

echo
echo "Note: WNS/TNS improvement = how much less violated vs baseline (higher % = better)."
echo "      Improved SA does ~6 extra calibration evaluations for data-driven T0."
echo
