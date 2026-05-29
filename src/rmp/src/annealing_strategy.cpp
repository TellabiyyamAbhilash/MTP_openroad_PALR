// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2025-2026, The OpenROAD Authors
//
// =============================================================================
// IMPROVED VERSION — Changes from upstream:
//   1. SA decisions now driven by SolutionSlack::composite_score_ instead of
//      WNS-only. The composite folds in WNS + TNS + violation count + DPL
//      failure penalty, giving SA a holistic timing target.
//   2. WNS is preserved in logs for human-readable progress (engineers think
//      in WNS), but acceptance / best-tracking compares composite scores.
//   3. Acceptance probability uses the same composite delta — units are
//      seconds-equivalent so the existing temperature scale (set from the
//      required time of the worst path) still works without retuning.
//
// HEADER-LEVEL ASSUMPTION:
//   SolutionSlack must expose:
//     - composite_score_ : double      (set by Evaluate)
//     - timing_metrics_  : TimingMetrics (set by Evaluate)
//   See slack_tuning_strategy.cpp for the implementation that populates
//   these fields.
// =============================================================================

#include "annealing_strategy.h"

#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <utility>
#include <vector>

#include "absl/random/distributions.h"
#include "cut/abc_library_factory.h"
#include "db_sta/dbSta.hh"
#include "gia.h"
#include "map/if/if.h"
#include "map/mio/mio.h"
#include "map/scl/sclLib.h"
#include "map/scl/sclSize.h"
#include "misc/extra/extra.h"
#include "misc/nm/nm.h"
#include "misc/util/abc_global.h"
#include "misc/vec/vecPtr.h"
#include "odb/db.h"
#include "rsz/Resizer.hh"
#include "slack_tuning_strategy.h"
#include "sta/Delay.hh"
#include "sta/Graph.hh"
#include "utils.h"
#include "utl/Logger.h"
#include "utl/deleter.h"
#include "utl/unique_name.h"

namespace rmp {
using utl::RMP;

std::vector<GiaOp> AnnealingStrategy::RunStrategy(
    const std::vector<GiaOp>&        all_ops,
    const std::vector<sta::Vertex*>& candidate_vertices,
    cut::AbcLibrary&                 abc_library,
    sta::dbSta*                      sta,
    utl::UniqueName&                 name_generator,
    rsz::Resizer*                    resizer,
    utl::Logger*                     logger)
{
  // -------------------------------------------------------------------------
  // Step 1: read the ORIGINAL design's timing as SA's baseline.
  //
  // We deliberately do NOT call Evaluate(empty_ops) here — that path runs
  // RunGia(empty_ops), which still extracts the cone and re-maps it through
  // Abc_NtkMap. For some designs (e.g. tightly P&R-tuned cones) that re-map
  // is destructive, so SA would compare candidates against a degraded
  // reference and apply recipes that beat the degraded reference but are
  // still worse than the original. EvaluateCurrentState reads STA on the
  // untouched design, giving SA the correct comparison point.
  // -------------------------------------------------------------------------
  debugPrint(logger,
             RMP,
             "annealing",
             1,
             "Evaluating baseline from current (original) design state");

  std::vector<GiaOp> empty_ops;
  SolutionSlack      baseline_slack;
  baseline_slack.EvaluateCurrentState(sta, corner_);
  const double     baseline_composite = baseline_slack.composite_score_;
  const sta::Slack baseline_wns_value = baseline_slack.timing_metrics_.wns;

  logger->info(RMP,
               60,
               "Baseline (original design): composite={:.6e}, {}",
               baseline_composite,
               baseline_slack.timing_metrics_.toString());

  // -------------------------------------------------------------------------
  // Step 2: seed SA with `initial_ops_` random operations (existing behaviour)
  // -------------------------------------------------------------------------
  debugPrint(logger,
             RMP,
             "annealing",
             1,
             "Generating and evaluating the initial random solution");

  std::vector<GiaOp> ops;
  ops.reserve(initial_ops_);
  for (size_t i = 0; i < initial_ops_; i++) {
    const auto idx = absl::Uniform<size_t>(random_, 0, all_ops.size());
    ops.push_back(all_ops[idx]);
  }

  SolutionSlack sol_slack{ops};
  auto [worst_slack, required] = sol_slack.Evaluate(candidate_vertices,
                                                    abc_library,
                                                    corner_,
                                                    sta,
                                                    name_generator,
                                                    resizer,
                                                    logger);
  double composite = sol_slack.composite_score_;

  // -------------------------------------------------------------------------
  // Temperature, cooling schedule, and stagnation defaults.
  //
  // T₀ is calibrated data-driven from the initial composite delta.  This
  // is robust to the parasitic model: the old "0.1 × |baseline_WNS|" formula
  // broke when estimateWireParasitics() replaced SPEF with a lighter wire RC
  // model, shrinking apparent WNS from e.g. -205 ps (SPEF) to +38 ps
  // (estimated) — T0 hit the 10-ps floor while real composite deltas were
  // ~200 ps, freezing SA on the very first move.
  //
  // T₀ = |initial_delta| gives accept_prob ≈ 1/e ≈ 0.37 for a move of the
  // same scale as the initial worsening — canonical warm-start acceptance.
  // -------------------------------------------------------------------------
  if (!temperature_) {
    constexpr float kMinT0 = 1.0e-13f;  // 0.1 fs floor — only guards T=0
    const double delta_abs
        = std::abs(static_cast<double>(composite)
                   - static_cast<double>(baseline_composite));
    temperature_ = std::max(static_cast<float>(delta_abs), kMinT0);
  }

  // Geometric cooling: T(i) = T0 × alpha^i, alpha chosen so the last
  // iteration is ~0.5% of T0 (200× reduction).
  const float cooling_alpha
      = (iterations_ > 1)
            ? std::pow(0.005f,
                       1.0f / static_cast<float>(iterations_ - 1))
            : 1.0f;

  // If revert-on-stagnation isn't configured, default to N/5.
  const unsigned effective_revert_after
      = revert_after_.value_or(std::max(10u, iterations_ / 5));

  // Hard guard against catastrophic WNS regression.
  // Reference: use spef_wns_baseline_ (WNS measured with SPEF before
  // estimateWireParasitics replaced them) so the guard is calibrated on
  // real routed-wire delays.  When estimated parasitics give positive WNS,
  // using baseline_wns_value would set the threshold near 0 ps and reject
  // every candidate — spef_wns_baseline_ is always the more negative
  // (conservative) reference.
  const sta::Slack wns_guard_ref
      = std::min(spef_wns_baseline_, baseline_wns_value);
  // 10.00× |baseline_WNS| — sanity net only.
  // With the richer composite (KWNS_mean + TNS/N_viol + viol_count +
  // RMS_viol), the composite itself weighs the trade-off between WNS
  // regression and gains on the other axes.  This hard guard exists only
  // to reject pathological candidates (DPL meltdown, ABC produced a wholly
  // un-timeable netlist, etc.) and should fire essentially never on a
  // healthy design.  10× the baseline magnitude is loose enough that
  // Metropolis decides for normal candidates and tight enough to catch
  // true blow-ups.
  const sta::Slack max_wns_regression_abs
      = std::abs(wns_guard_ref) * 10.00f;

  logger->info(RMP, 52, "Resynthesis: starting simulated annealing");
  logger->info(RMP,
               53,
               "Initial temp: {:.4e}, cooling α: {:.4f}, "
               "revert_after: {}, initial composite: {:.6e}, {}",
               *temperature_,
               cooling_alpha,
               effective_revert_after,
               composite,
               sol_slack.timing_metrics_.toString());

  // -------------------------------------------------------------------------
  // Step 3: initialize "best" as the better of (baseline, random init).
  // The SA loop only ever improves on this anchor.
  // -------------------------------------------------------------------------
  double             best_composite;
  sta::Slack         best_worst_slack;
  std::vector<GiaOp> best_ops;
  if (composite > baseline_composite) {
    best_composite   = composite;
    best_worst_slack = worst_slack;
    best_ops         = ops;
  } else {
    best_composite   = baseline_composite;
    best_worst_slack = baseline_wns_value;
    best_ops         = empty_ops;
  }

  // Iterations since the last improvement to `best`. Reset on every new best;
  // when it crosses `effective_revert_after` we jump back to `best_ops`.
  unsigned iters_since_best = 0;

  // -------------------------------------------------------------------------
  // Annealing loop
  // -------------------------------------------------------------------------
  for (unsigned i = 0; i < iterations_; i++) {
    const float current_temp
        = *temperature_ * std::pow(cooling_alpha, static_cast<float>(i));

    // Revert-on-stagnation: if we've gone too long without finding a new best,
    // jump back to the best-known solution and continue exploring from there.
    if (iters_since_best >= effective_revert_after) {
      debugPrint(logger,
                 RMP,
                 "annealing",
                 1,
                 "Reverting to best after {} stagnant iterations",
                 iters_since_best);
      ops              = best_ops;
      composite        = best_composite;
      worst_slack      = best_worst_slack;
      iters_since_best = 0;
    }

    // Periodic progress log (every 10 iters).
    if ((i + 1) % 10 == 0) {
      logger->info(
          RMP,
          54,
          "Iter {}/{} T={:.4e} best composite={:.6e} best WNS={}",
          i + 1,
          iterations_,
          current_temp,
          best_composite,
          best_worst_slack);
    }

    // ----- generate + evaluate neighbor -----
    SolutionSlack s{ops};
    auto          new_ops = s.RandomNeighbor(all_ops, logger, random_);
    sol_slack             = SolutionSlack{new_ops};

    auto [worst_slack_new, _] = sol_slack.Evaluate(candidate_vertices,
                                                   abc_library,
                                                   corner_,
                                                   sta,
                                                   name_generator,
                                                   resizer,
                                                   logger);
    const double composite_new = sol_slack.composite_score_;

    // Hard WNS guard: catastrophic WNS regressions are rejected outright,
    // regardless of what the composite score thinks. Reference wns_guard_ref
    // is min(spef_wns_baseline_, baseline_wns_value) — i.e. the more negative
    // of the two, so when estimated parasitics give a positive baseline WNS the
    // SPEF value is used instead (preventing the guard from rejecting every move).
    if (worst_slack_new
        < wns_guard_ref - max_wns_regression_abs) {
      debugPrint(logger,
                 RMP,
                 "annealing",
                 1,
                 "Rejecting catastrophic WNS regression: WNS_new={} "
                 "(spef_ref={}, limit -{})",
                 worst_slack_new,
                 wns_guard_ref,
                 max_wns_regression_abs);
      ++iters_since_best;
      continue;
    }

    // ----- Metropolis acceptance test on COMPOSITE score -----
    // Higher composite = better. composite_new < composite means the new
    // solution is worse, so we accept probabilistically based on how much
    // worse and how hot.
    if (composite_new < composite) {
      const float accept_prob
          = current_temp <= 0.0f
                ? 0.0f
                : std::exp(static_cast<float>(composite_new - composite)
                           / current_temp);

      debugPrint(logger,
                 RMP,
                 "annealing",
                 1,
                 "current composite={:.6e}, new={:.6e} (WNS {}), accept_prob={}",
                 composite,
                 composite_new,
                 worst_slack_new,
                 accept_prob);

      if (absl::Uniform<float>(random_, 0, 1) >= accept_prob) {
        debugPrint(logger,
                   RMP,
                   "annealing",
                   1,
                   "Rejecting worse solution (composite={:.6e})",
                   composite_new);
        ++iters_since_best;
        continue;
      }
      debugPrint(logger,
                 RMP,
                 "annealing",
                 1,
                 "Accepting worse solution (composite={:.6e})",
                 composite_new);
    } else {
      debugPrint(logger,
                 RMP,
                 "annealing",
                 1,
                 "current composite={:.6e}, new={:.6e} (WNS {}), accepting",
                 composite,
                 composite_new,
                 worst_slack_new);
    }

    // ----- accepted: update current state -----
    ops         = std::move(new_ops);
    composite   = composite_new;
    worst_slack = worst_slack_new;

    // ----- update best-known if strictly better in composite -----
    if (composite > best_composite) {
      best_composite   = composite;
      best_worst_slack = worst_slack;
      best_ops         = ops;
      iters_since_best = 0;
      debugPrint(logger,
                 RMP,
                 "annealing",
                 1,
                 "New best: composite={:.6e}, WNS={}, {}",
                 best_composite,
                 best_worst_slack,
                 sol_slack.timing_metrics_.toString());
    } else {
      ++iters_since_best;
    }
  }

  // -------------------------------------------------------------------------
  // Step 4: final guard — if SA never beat the baseline, return empty ops so
  // the caller leaves the design alone. (best_ops is already the empty list
  // in that case because we anchored it to baseline up front, but log so the
  // user knows why nothing was applied.)
  // -------------------------------------------------------------------------
  if (best_composite <= baseline_composite) {
    logger->info(RMP,
                 61,
                 "Simulated annealing complete. No improvement over baseline "
                 "(baseline composite={:.6e}, best={:.6e}); returning no-op.",
                 baseline_composite,
                 best_composite);
    // No-op path: nothing to compare against in the final-apply log later.
    last_best_composite_ = std::numeric_limits<double>::quiet_NaN();
    return empty_ops;
  }

  logger->info(
      RMP,
      55,
      "Simulated annealing complete. Best composite={:.6e}, best WNS={} "
      "(baseline composite={:.6e}, baseline WNS={})",
      best_composite,
      best_worst_slack,
      baseline_composite,
      baseline_wns_value);

  // Stash for OptimizeDesign's post-apply comparison log (RMP-0261).
  last_best_composite_ = best_composite;
  return best_ops;
}

}  // namespace rmp