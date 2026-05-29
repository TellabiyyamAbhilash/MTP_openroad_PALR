#!/usr/bin/env bash
# Sweep resynth_annealing across several seeds and iterations on the post-PnR gcd_final design
# and aggregate baseline-vs-after WNS/TNS/FEPs QoR.
#
# Requirements: openroad in PATH, run from src/rmp/test/.
#   ./bench_routed_qor.sh             
#   SEEDS="1 2 3"  ITERS="90 150"  ./bench_routed_qor.sh
#   OPENROAD=../../../build/src/openroad ./bench_routed_qor.sh
set -u

OPENROAD="${OPENROAD:-openroad}"
SEEDS="${SEEDS:-50 100 200 500 750 1000 1250}"
ITERS="${ITERS:-100 200 300 400 500 600 750}"
# SEEDS="${SEEDS:-50}"
# ITERS="${ITERS:-100}"
CORNER="${CORNER:-slow}"
TCL="gcd_routed_qor.tcl"
LOG_DIR="${LOG_DIR:-./qor_logs}"

if [[ ! -f "${TCL}" ]]; then
  echo "ERROR: ${TCL} not found; run from src/rmp/test/" >&2
  exit 1
fi

mkdir -p "${LOG_DIR}"

# Single result line per run -> tab-separated table at the end.
results_file="$(mktemp)"
trap 'rm -f "${results_file}"' EXIT

# Added viols_before, viols_after, viols_delta to the header
printf 'seed\titers\twns_before_ps\twns_after_ps\twns_delta_ps\ttns_before_ps\ttns_after_ps\ttns_delta_ps\tviols_before\tviols_after\tviols_delta\telapsed_ms\n' \
  > "${results_file}"

# Nested loops to test every combination of SEED and ITERS
for seed in ${SEEDS}; do
  for iter in ${ITERS}; do
    log="${LOG_DIR}/qor_seed${seed}_iters${iter}.log"
    echo ">>> seed=${seed} iters=${iter} corner=${CORNER}"
    
    # Pass the current loop's iter to the TCL script
    SEED="${seed}" ITERS="${iter}" CORNER="${CORNER}" \
      "${OPENROAD}" -no_init -exit "${TCL}" > "${log}" 2>&1
    rc=$?
    
    if [[ ${rc} -ne 0 ]]; then
      echo "  FAILED (exit ${rc}); see ${log}" >&2
      continue
    fi

    # The TCL script prints one machine-readable line: "RESULT seed=.. ..."
    result_line="$(grep -E '^RESULT ' "${log}" | tail -n1)"
    if [[ -z "${result_line}" ]]; then
      echo "  no RESULT line in ${log}" >&2
      continue
    fi

    # Pull out fields: pattern key=value, separated by spaces.
    get() { sed -nE "s/.* $1=([^ ]+).*/\1/p" <<<"${result_line}"; }
    wns_b=$(get wns_before_ps)
    wns_a=$(get wns_after_ps)
    wns_d=$(get wns_delta_ps)
    tns_b=$(get tns_before_ps)
    tns_a=$(get tns_after_ps)
    tns_d=$(get tns_delta_ps)
    viols_b=$(get viols_before)
    viols_a=$(get viols_after)
    viols_d=$(get viols_delta)
    ms=$(get elapsed_ms)

    # Append to TSV file
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
      "${seed}" "${iter}" "${wns_b}" "${wns_a}" "${wns_d}" \
      "${tns_b}" "${tns_a}" "${tns_d}" \
      "${viols_b}" "${viols_a}" "${viols_d}" "${ms}" >> "${results_file}"

    # Print clean summary to terminal
    printf '  WNS  %8s -> %8s  (delta %s ps)\n' "${wns_b}" "${wns_a}" "${wns_d}"
    printf '  TNS  %8s -> %8s  (delta %s ps)\n' "${tns_b}" "${tns_a}" "${tns_d}"
    printf '  FEPs %8s -> %8s  (delta %s)\n' "${viols_b}" "${viols_a}" "${viols_d}"
    printf '  TIME %s ms\n\n' "${ms}"
    
  done
done

echo
echo "============================================= SUMMARY ============================================="
# Print nicely aligned columns
column -t -s $'\t' < "${results_file}"

# Mean delta across all runs (skips header line)
# Columns: 5=wns_delta, 8=tns_delta, 11=viols_delta
awk -F'\t' 'NR>1 { wd+=$5; td+=$8; vd+=$11; n+=1 }
            END { if (n>0)
                    printf "\nMean over %d runs: WNS delta = %+.4f ps | TNS delta = %+.4f ps | FEP delta = %+.1f\n",
                           n, wd/n, td/n, vd/n }' "${results_file}"