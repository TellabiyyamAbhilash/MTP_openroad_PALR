# restructure_iterative — Full Implementation Plan

**Author:** Session context document for resuming work  
**Branch:** master (working tree has local changes)  
**Last working state:** `aes_iterative` regression test passing with single-endpoint BLIF pipeline

---

## 1. Project Background

**OpenROAD** is an end-to-end RTL-to-GDSII EDA flow. The `rmp` module (Logic Restructure) implements gate-level netlist optimization using ABC as the optimization engine.

### EDA flow context

```
Synthesis (gate-level Verilog)
    │
    ├─► Stage 1: restructure here → zero parasitics, pure gate delay
    ▼
Placement  ← estimate_parasitics -placement
    │
    ├─► Stage 2: restructure here (most common) → estimated RC from wire length
    ▼
Global Route  ← estimate_parasitics -global_routing
    │
    ├─► Stage 3: restructure here → routing-topology-aware RC
    ▼
Detailed Route → extract_parasitics (RCX) → read_spef
    │
    ├─► Stage 4: ECO restructure → actual silicon parasitics (most accurate)
    ▼
Sign-off timing (final WNS/TNS)
```

**Critical fact:** Pre-route WNS/TNS will differ from post-route WNS/TNS by 10–30% because routing adds real wire parasitics. The current test `aes_iterative_nan45.tcl` runs at Stage 1 (zero parasitics, Verilog only). The `postABC()` function calls `estimate_parasitics_->estimateWireParasitics()` which re-estimates using whatever source was set up before restructuring was called.

---

## 2. Existing rmp methods — comparison table

| Method | Invocation | Cone extraction | Scoring signal | ABC pipeline | ECO? |
|--------|-----------|----------------|---------------|-------------|------|
| `resynth` | `restructure` Tcl cmd | `getBlob` — **1 endpoint** | ABC delay (parsed log) | BLIF files + `Cmd_CommandExecute` | No |
| `resynthAnnealing` | `restructure_annealing` | `GetEndpoints` — **all violating** | `worstSlack` via OpenSTA | GIA in-memory ops | Yes (begin/undo per eval) |
| `resynthGenetic` | `restructure_genetic` | `GetEndpoints` — **all violating** | `worstSlack` via OpenSTA | GIA in-memory ops | Yes |
| **`restructure_iterative` (current)** | `restructure_iterative` | `getBlob` — **1 endpoint** ← PROBLEM | ABC delay (parsed log) | BLIF files + `Cmd_CommandExecute` | No |
| **`restructure_iterative` (target)** | `restructure_iterative` | `LogicExtractorFactory` — **all violating** | `worstSlack` via OpenSTA | In-memory ABC via frame | Yes (begin/undo per eval) |

---

## 3. Current implementation — exact state

### Files

| File | Status |
|------|--------|
| `src/rmp/src/iterative_restructure.h` | EXISTS — current implementation |
| `src/rmp/src/iterative_restructure.cpp` | EXISTS — current implementation |
| `src/rmp/test/aes_iterative.ok` | EXISTS — golden output (must be regenerated after changes) |
| `src/rmp/test/aes_iterative_nan45.tcl` | EXISTS — test script |
| `src/rmp/test/CMakeLists.txt` | EXISTS — has `aes_iterative` entry |
| `src/rmp/test/BUILD` | EXISTS — has `aes_iterative` in COMPULSORY_TESTS |

### Current `iterative_restructure.h` (verbatim members)

```cpp
// src/rmp/src/iterative_restructure.h
#pragma once
#include <random>
#include <string>
#include <vector>

namespace rmp {
class Restructure;

class IterativeRestructure {
 public:
  explicit IterativeRestructure(Restructure* restructure);
  void setIters(unsigned n)       { iters_ = n; }
  void setSeed(int s)             { seed_ = s; }
  void setTemperature(float t)    { temperature_ = t; }
  void setInitialOps(unsigned n)  { initial_ops_ = n; }
  void setRevertAfter(unsigned n) { revert_after_ = n; }

  void run(const std::string& liberty_file_name,
           float slack_threshold,
           unsigned max_depth,
           const std::string& workdir_name,
           const std::string& abc_logfile);

 private:
  using Script = std::vector<std::string>;

  Script randomScript(std::mt19937& rng) const;
  Script mutate(const Script& s, std::mt19937& rng) const;
  void writeAbcScript(const Script& script,
                      const std::string& blif_in,
                      const std::string& out_blif,
                      const std::string& script_file) const;
  float evaluate(const Script& script);
  void commit(const Script& best_script);
  bool parseAbcDelay(const std::string& log_file, float& delay) const;

  Restructure* r_;           // borrowed
  unsigned iters_       = 50;
  int      seed_        = 0;
  float    temperature_ = 1.0;
  unsigned initial_ops_ = 6;
  unsigned revert_after_= 0;  // 0 = disabled
  std::vector<std::string> alphabet_;
};
}  // namespace rmp
```

### Current `run()` flow (problem area)

```cpp
// BUG: getBlob picks ONE endpoint (has a `break` after finding first valid path)
r_->reset();
r_->block_ = r_->db_->getChip()->getBlock();
r_->logfile_ = abc_logfile;
r_->lib_file_names_.emplace_back(liberty_file_name);
r_->work_dir_name_ = workdir_name + "/";
if (r_->is_area_mode_) { r_->removeConstCells(); }
r_->getBlob(max_depth);          // ← picks EXACTLY ONE endpoint, then break
if (r_->path_insts_.empty()) { return; }
// ... SA loop calling evaluate() and commit() ...
r_->postABC(slack_threshold);
```

### Current `evaluate()` flow (what will be replaced)

```
1. Blif::writeBlif(blif_in)  — writes disk file
2. writeAbcScript(script, blif_in, "", script_file)  — writes TCL with read_lib + read_blif -n + strash + ops + map + print_stats
3. dup2 stdout to log_file  — fd-level redirect to capture ABC output
4. Abc_Start() → Cmd_CommandExecute(frame, "source script_file") → Abc_Stop()
5. Restore stdout fd
6. parseAbcDelay(log_file)  — parse "Delay = NN.NN" from print_stats output
7. return -delay  (higher = better)
```

### Current `commit()` flow (what will be replaced)

```
1. Blif::writeBlif(blif_in)
2. writeAbcScript(script, blif_in, blif_out, script_file)  — ends in write_blif
3. Abc_Start() → Cmd_CommandExecute(frame, "source script_file") → Abc_Stop()
4. blif.readBlif(blif_out, r_->block_)  — reads BLIF back into ODB
```

---

## 4. Root cause of the problem

In `src/rmp/src/Restructure.cpp` lines 344–362, `getEndPoints()` has this logic:

```cpp
for (auto& end_point : end_points) {
  if (!is_area_mode_) {
    // ... get path, check depth ...
    if (expanded.size() / 2 > max_depth) {
      ends.insert(end_point->pin());
      break;   // ← ONLY ONE ENDPOINT IS EVER ADDED IN TIMING MODE
    }
  } else {
    ends.insert(end_point->pin());  // area mode: all endpoints
  }
}
```

The comment says "Use only one end point to limit blob size for timing." This means:
- Optimizing one cone can fix that cone while introducing violations on shared logic
- TNS can worsen even if WNS marginally improves
- The annealing/genetic methods use `GetEndpoints` (all violating) via `rmp/src/utils.h`

---

## 5. Target architecture

```
run() changes:
  GetEndpoints(all violating) → candidate_vertices
  AbcLibraryFactory → abc_library_  (built from OpenSTA DB, no liberty file read)
  LogicExtractorFactory(all vertices) → logic_cut_
  (logic_cut_ stored as member for evaluate/commit)

evaluate() changes:
  beginEco(block)
  logic_cut_.BuildMappedAbcNetwork(abc_library_, network, logger) → Abc_Ntk_t* start
  Install library in ABC frame: Abc_FrameSetLibGen(mio_library)
  Load network into frame: Abc_FrameReplaceCurrentNetwork(frame, Abc_NtkToLogic(start))
  Cmd_CommandExecute: "strash" + ops + "map" (NO read_lib, NO read_blif)
  Extract result: Abc_FrameReadNtk(frame)
  logic_cut_.InsertMappedAbcNetwork(result, ...) → temporarily modifies ODB
  endEco(block)
  estimate_parasitics_->estimateWireParasitics()  (update parasitics for changed nets)
  sta->worstSlack(corner, MinMax::max(), slack, vertex)  → READ ACTUAL STA SLACK
  undoEco(block)  → roll back ODB to pre-evaluation state
  return worst_slack  (higher = better; can be positive when no violations)

commit() changes:
  (same as evaluate but NO undoEco — change is permanent)
  logic_cut_.BuildMappedAbcNetwork → load → run best script → InsertMappedAbcNetwork
  r_->postABC(slack_threshold)  (re-estimate parasitics after final commit)
```

---

## 6. Verified API signatures (from actual headers)

### `src/cut/include/cut/logic_extractor.h`

```cpp
class LogicExtractorFactory {
 public:
  LogicExtractorFactory(sta::dbSta* open_sta, utl::Logger* logger);
  LogicExtractorFactory& AppendEndpoint(sta::Vertex* vertex);
  LogicCut BuildLogicCut(AbcLibrary& abc_network);
};
```

### `src/cut/include/cut/logic_cut.h`

```cpp
class LogicCut {
 public:
  const sta::InstanceSet& cut_instances() const;
  bool IsEmpty() const;

  // Returns a mapped Abc_Ntk_t* built from the cut's instances.
  utl::UniquePtrWithDeleter<abc::Abc_Ntk_t> BuildMappedAbcNetwork(
      AbcLibrary& abc_library,
      sta::dbNetwork* network,
      utl::Logger* logger);

  // Stitches abc_network back into ODB permanently.
  void InsertMappedAbcNetwork(abc::Abc_Ntk_t* abc_network,
                              AbcLibrary& abc_library,
                              sta::dbNetwork* network,
                              utl::UniqueName& unique_name,
                              utl::Logger* logger);
};
```

### `src/cut/include/cut/abc_library_factory.h`

```cpp
class AbcLibraryFactory {
 public:
  explicit AbcLibraryFactory(utl::Logger* logger);
  AbcLibraryFactory& AddDbSta(sta::dbSta* db_sta);
  AbcLibraryFactory& AddResizer(rsz::Resizer* resizer);
  AbcLibraryFactory& SetCorner(sta::Scene* corner);  // r_->open_sta_->cmdScene()
  AbcLibrary Build();
};

class AbcLibrary {
 public:
  abc::SC_Lib* abc_library();
  abc::Mio_Library_t* mio_library();  // needed for Abc_FrameSetLibGen
  bool IsSupportedCell(const std::string& cell_name);
};
```

### `src/rmp/src/utils.h`

```cpp
namespace rmp {
std::vector<sta::Vertex*> GetEndpoints(sta::dbSta* sta,
                                       rsz::Resizer* resizer,
                                       sta::Slack slack_threshold);
}
```

### ODB ECO API (`src/odb/include/odb/db.h` lines 7650–7665)

```cpp
// All static methods on dbDatabase:
static void beginEco(dbBlock* block);
static void endEco(dbBlock* block);
static void commitEco(dbBlock* block);
static void undoEco(dbBlock* block);
```

### worstSlack API (from `src/rmp/src/slack_tuning_strategy.cpp`)

```cpp
// Exact usage pattern:
sta::Slack worst_slack;
sta::Vertex* worst_vertex = nullptr;
sta->worstSlack(corner, sta::MinMax::max(), worst_slack, worst_vertex);
// corner = r_->open_sta_->cmdScene()
```

### ABC frame API (from `gia.cpp` and ABC headers)

```cpp
// From gia.cpp — proven usage pattern for in-memory pipeline:
auto* library = static_cast<abc::Mio_Library_t*>(mapped_abc_network->pManFunc);
abc::Abc_FrameSetLibGen(library);  // install library for map command

// For setting current network in frame (eliminate read_blif):
abc::Abc_FrameReplaceCurrentNetwork(frame, ntk);  // sets as current network

// For getting result after Cmd_CommandExecute:
abc::Abc_Ntk_t* result = abc::Abc_FrameReadNtk(frame);
```

### `Restructure` members accessible to `IterativeRestructure` (via friend)

```cpp
// From src/rmp/include/rmp/Restructure.h — IterativeRestructure is friend
r_->logger_           // utl::Logger*
r_->name_generator_   // utl::UniqueName&    ← needed for InsertMappedAbcNetwork
r_->open_sta_         // sta::dbSta*
r_->resizer_          // rsz::Resizer*
r_->db_               // odb::dbDatabase*
r_->block_            // odb::dbBlock*
r_->estimate_parasitics_  // est::EstimateParasitics*
r_->lib_file_names_   // std::vector<std::string>  (still needed for fallback)
r_->work_dir_name_    // std::string
r_->path_insts_       // std::set<odb::dbInst*>  (can be populated from cut_instances)
r_->is_area_mode_     // bool
r_->slack_threshold_  // sta::Slack
r_->blif_call_id_     // int   (used by Blif constructor, can be removed when BLIF gone)
r_->locell_, r_->loport_, r_->hicell_, r_->hiport_  // tie cell strings
```

---

## 7. Detailed implementation plan — phase by phase

### Phase 1 — Multi-endpoint extraction (replaces `getBlob`)
**Impact:** Biggest quality win. Fixes the root architectural problem.  
**Risk:** Low — only changes `run()`, not `evaluate()` or `commit()`.

**Changes to `iterative_restructure.h`:**

Add new includes and members:
```cpp
#include "cut/abc_library_factory.h"
#include "cut/logic_cut.h"
#include "cut/logic_extractor.h"
#include "rmp/utils.h"
#include <optional>

// New private members:
std::optional<cut::AbcLibrary> abc_library_;
std::optional<cut::LogicCut>   logic_cut_;
```

**Changes to `iterative_restructure.cpp` — `run()`:**

Replace the block starting with `r_->reset()` through `r_->getBlob(max_depth)`:

```cpp
// Old (REMOVE):
r_->reset();
r_->block_ = r_->db_->getChip()->getBlock();
if (!r_->block_) { return; }
r_->logfile_ = abc_logfile;
r_->lib_file_names_.emplace_back(liberty_file_name);
r_->work_dir_name_ = workdir_name + "/";
if (r_->is_area_mode_) { r_->removeConstCells(); }
r_->getBlob(max_depth);
if (r_->path_insts_.empty()) { ... return; }

// New (REPLACE WITH):
r_->block_ = r_->db_->getChip()->getBlock();
if (!r_->block_) { return; }
r_->work_dir_name_ = workdir_name + "/";

// STA preamble (matches pattern in slack_tuning_strategy.cpp)
r_->open_sta_->ensureGraph();
r_->open_sta_->ensureLevelized();
r_->open_sta_->searchPreamble();
for (auto mode : r_->open_sta_->modes()) {
  r_->open_sta_->ensureClkNetwork(mode);
}

// Step 1: collect ALL violating endpoints (not just one)
auto candidate_vertices = GetEndpoints(r_->open_sta_, r_->resizer_, slack_threshold);
if (candidate_vertices.empty()) {
  r_->logger_->info(RMP, 200, "Iterative: no violating endpoints found.");
  return;
}
r_->logger_->info(RMP, 200, "Iterative: {} violating endpoints.",
                  candidate_vertices.size());

// Step 2: build AbcLibrary from loaded OpenSTA database (no liberty file I/O)
cut::AbcLibraryFactory factory(r_->logger_);
factory.AddDbSta(r_->open_sta_)
       .AddResizer(r_->resizer_)
       .SetCorner(r_->open_sta_->cmdScene());
abc_library_.emplace(factory.Build());

// Step 3: build unified LogicCut covering all violating endpoints
cut::LogicExtractorFactory extractor(r_->open_sta_, r_->logger_);
for (sta::Vertex* v : candidate_vertices) {
  extractor.AppendEndpoint(v);
}
logic_cut_.emplace(extractor.BuildLogicCut(*abc_library_));

if (logic_cut_->IsEmpty()) {
  r_->logger_->info(RMP, 200, "Iterative: extracted cut is empty.");
  return;
}
r_->logger_->info(RMP, 200, "Iterative: cut has {} instances.",
                  logic_cut_->cut_instances().size());
```

**Note on `max_depth` parameter:** Keep in the Tcl API signature but do not use it in
the new extraction path. `LogicExtractorFactory` does its own bounded BFS.
Keep `liberty_file_name` for backward compatibility (the `read_lib` in the ABC
script still needs it if the command-based pipeline is kept).

---

### Phase 2 — In-memory ABC pipeline (eliminates file I/O)
**Impact:** Eliminates 2–3 disk files per SA iteration (100–150 ops for 50 iters).  
**Risk:** Medium — must use correct ABC frame API sequence.

**Reference pattern from `src/rmp/src/gia.cpp` lines 256–386:**

The existing GIA pipeline does:
```cpp
auto mapped = cut.BuildMappedAbcNetwork(abc_library, network, logger);
auto* library = static_cast<abc::Mio_Library_t*>(mapped->pManFunc);
abc::Abc_FrameSetLibGen(library);   // install library (no read_lib needed!)
auto logic_ntk = WrapUnique(abc::Abc_NtkToLogic(mapped.get()));
// ... GIA ops on logic_ntk ...
abc::Abc_NtkStrash(logic_ntk.get(), ...)  // equivalent to "strash" command
abc::Abc_NtkMap(logic_ntk.get(), ...)     // equivalent to "map" command
cut.InsertMappedAbcNetwork(result.get(), abc_library, network, name_gen, logger);
```

**Changes to `evaluate()` — new in-memory flow:**

```cpp
float IterativeRestructure::evaluate(const Script& script)
{
  // Step 1: build start network in-memory (no BLIF write)
  auto mapped = logic_cut_->BuildMappedAbcNetwork(
      *abc_library_, r_->open_sta_->getDbNetwork(), r_->logger_);
  if (!mapped) { return -std::numeric_limits<float>::infinity(); }

  // Step 2: install library in ABC frame (replaces "read_lib" command)
  auto* mio_library = static_cast<abc::Mio_Library_t*>(mapped->pManFunc);
  abc::Abc_FrameSetLibGen(mio_library);

  // Step 3: load network into frame (replaces "read_blif -n" command)
  auto logic_ntk = WrapUnique(abc::Abc_NtkToLogic(mapped.get()));
  abc::Abc_FrameReplaceCurrentNetwork(frame, logic_ntk.release());

  // Step 4: run script (strash + ops + map) — no read_lib, no read_blif
  const std::string cmds = buildCommandString(script);  // see below
  const int rc = Cmd_CommandExecute(frame, cmds.c_str());
  if (rc != 0) { return -std::numeric_limits<float>::infinity(); }

  // Step 5: get result
  abc::Abc_Ntk_t* result = abc::Abc_FrameReadNtk(frame);
  if (!result) { return -std::numeric_limits<float>::infinity(); }

  // Step 6: ECO insert + measure worstSlack + undo
  auto* block = r_->block_;
  odb::dbDatabase::beginEco(block);
  logic_cut_->InsertMappedAbcNetwork(
      result, *abc_library_, r_->open_sta_->getDbNetwork(),
      r_->name_generator_, r_->logger_);
  odb::dbDatabase::endEco(block);

  r_->estimate_parasitics_->estimateWireParasitics();

  sta::Slack worst_slack;
  sta::Vertex* worst_vertex = nullptr;
  r_->open_sta_->worstSlack(
      r_->open_sta_->cmdScene(), sta::MinMax::max(), worst_slack, worst_vertex);

  odb::dbDatabase::undoEco(block);

  return worst_slack;  // higher = better (positive means no violations)
}
```

**Helper `buildCommandString()`:**

```cpp
// Replaces writeAbcScript() — generates inline ABC commands without files
std::string IterativeRestructure::buildCommandString(const Script& script) const
{
  std::string cmd = "strash";
  for (const auto& op : script) {
    cmd += "; " + op;
  }
  cmd += "; map -B 0.2 -F 20";
  return cmd;
}
```

**Note on Abc_Start/Abc_Stop:** In the current approach, `Abc_Start()`/`Abc_Stop()` is
called per iteration. With in-memory network loading, we can optionally keep a persistent
ABC frame across iterations (call `Abc_Start()` once in `run()`, `Abc_Stop()` after the
SA loop). This would be a performance improvement. However, ABC's global frame state may
accumulate garbage; the safer approach is still per-iteration init/stop. Decide based on
testing.

**Changes to `commit()`:**

```cpp
void IterativeRestructure::commit(const Script& script)
{
  // Same as evaluate() but without undoEco — change is permanent
  auto mapped = logic_cut_->BuildMappedAbcNetwork(
      *abc_library_, r_->open_sta_->getDbNetwork(), r_->logger_);
  if (!mapped) {
    r_->logger_->warn(RMP, 211, "Iterative: final commit failed, netlist unchanged.");
    return;
  }

  auto* mio_library = static_cast<abc::Mio_Library_t*>(mapped->pManFunc);
  abc::Abc_FrameSetLibGen(mio_library);
  auto logic_ntk = WrapUnique(abc::Abc_NtkToLogic(mapped.get()));
  abc::Abc_FrameReplaceCurrentNetwork(frame, logic_ntk.release());

  const std::string cmds = buildCommandString(script);
  const int rc = Cmd_CommandExecute(frame, cmds.c_str());
  if (rc != 0) {
    r_->logger_->warn(RMP, 211, "Iterative: final ABC run failed, netlist unchanged.");
    return;
  }

  abc::Abc_Ntk_t* result = abc::Abc_FrameReadNtk(frame);
  if (!result) {
    r_->logger_->warn(RMP, 211, "Iterative: ABC returned null network, unchanged.");
    return;
  }

  logic_cut_->InsertMappedAbcNetwork(
      result, *abc_library_, r_->open_sta_->getDbNetwork(),
      r_->name_generator_, r_->logger_);
}
```

---

### Phase 3 — Scoring update (worstSlack replaces ABC delay)
**Impact:** SA now optimizes the right metric — actual STA timing with loaded parasitics.  
**Risk:** Low once Phase 2 is done — scoring change is intrinsic to the ECO-based evaluate().

**Changes to SA scoring in `run()`:**

```cpp
// Old: float current_score = evaluate(current);  // returned -delay
// New: same evaluate() call but now returns worstSlack directly

// Log message update:
r_->logger_->info(RMP, 201, "Iterative: start. initial worst_slack = {}", current_score);
// ...
r_->logger_->info(RMP, 202, "Iter {}: T={}, best worst_slack={}", i+1, T, best_score);
r_->logger_->info(RMP, 203, "Iterative: done. final worst_slack = {}", best_score);
```

The SA acceptance criterion (`cand_score >= current_score`) stays identical — higher is better.

**Functions to REMOVE (no longer needed after Phase 3):**
- `writeAbcScript()` — replaced by `buildCommandString()`
- `parseAbcDelay()` — scoring is now from OpenSTA, not ABC log
- All fd-level stdout redirect (`dup`/`dup2`/`saved_stdout` dance) — `print_stats` is never called

---

### Phase 4 — New `iterative_restructure.h` (complete target)

```cpp
// SPDX-License-Identifier: BSD-3-Clause
#pragma once

#include <optional>
#include <random>
#include <string>
#include <vector>

#include "cut/abc_library_factory.h"
#include "cut/logic_cut.h"
#include "cut/logic_extractor.h"
#include "rmp/utils.h"

namespace rmp {
class Restructure;

class IterativeRestructure {
 public:
  explicit IterativeRestructure(Restructure* restructure);

  void setIters(unsigned n)       { iters_ = n; }
  void setSeed(int s)             { seed_ = s; }
  void setTemperature(float t)    { temperature_ = t; }
  void setInitialOps(unsigned n)  { initial_ops_ = n; }
  void setRevertAfter(unsigned n) { revert_after_ = n; }

  void run(const std::string& liberty_file_name,
           float slack_threshold,
           unsigned max_depth,            // kept for API compat, no longer used
           const std::string& workdir_name,
           const std::string& abc_logfile);

 private:
  using Script = std::vector<std::string>;

  Script randomScript(std::mt19937& rng) const;
  Script mutate(const Script& s, std::mt19937& rng) const;

  // Builds inline ABC command string for the frame (no files).
  std::string buildCommandString(const Script& script) const;

  // Evaluate one candidate: ECO insert → measure worstSlack → undoEco.
  // Returns worstSlack (higher = better, positive = no violations).
  // Returns -infinity on failure.
  float evaluate(const Script& script);

  // Apply the best candidate permanently (no undoEco).
  void commit(const Script& best_script);

  Restructure* r_;
  unsigned iters_        = 50;
  int      seed_         = 0;
  float    temperature_  = 1.0;
  unsigned initial_ops_  = 6;
  unsigned revert_after_ = 0;

  std::optional<cut::AbcLibrary> abc_library_;
  std::optional<cut::LogicCut>   logic_cut_;

  std::vector<std::string> alphabet_;
};
}  // namespace rmp
```

---

## 8. Required includes in `iterative_restructure.cpp`

```cpp
// KEEP:
#include "iterative_restructure.h"
#include "misc/util/abc_global.h"    // MUST be before abcapis.h
#include "base/main/abcapis.h"
#include "base/abc/abc.h"
#include "odb/db.h"
#include "rmp/Restructure.h"
#include "utl/Logger.h"

// ADD:
#include "cut/abc_library_factory.h"
#include "cut/logic_cut.h"
#include "cut/logic_extractor.h"
#include "rmp/utils.h"
#include "db_sta/dbSta.hh"
#include "sta/Delay.hh"          // sta::Slack, sta::MinMax

// REMOVE (no longer needed):
// #include <fcntl.h>             (was for open() during stdout redirect)
// #include <unistd.h>            (was for dup/dup2)
// #include <cstdio>              (was for fflush)
// #include <filesystem>          (was for temp file cleanup)
// #include <fstream>             (was for writeAbcScript)
// #include <sstream>             (was for parseAbcDelay)
// #include "cut/blif.h"          (BLIF no longer used)
// #include "cut/abc_init.h"      (if abcInit() only needed by BLIF flow)
```

---

## 9. CMakeLists and BUILD changes

### No new dependencies needed

Both `cut` and `rmp` are already in the dependency graph. `IterativeRestructure` is compiled
as part of `rmp`. The headers `cut/abc_library_factory.h`, `cut/logic_cut.h`,
`cut/logic_extractor.h` are already used by other rmp translation units
(`gia.cpp`, `slack_tuning_strategy.cpp`).

**Verify:** `grep -r "cut/logic_cut" src/rmp/src/CMakeLists.txt`  
If `cut` is not listed as a dependency there, add it.

---

## 10. Test plan

### Test 1: Update `aes_iterative_nan45.tcl` (existing test — must be updated)

Current test reads only Verilog (Stage 1 — zero parasitics). Should be updated to
run at Stage 2 (placed DEF + placement-based estimated parasitics) for realistic scoring:

```tcl
# aes_iterative_nan45.tcl — proposed update
source "helpers.tcl"

read_liberty ./Nangate45/Nangate45_typ.lib
read_lef ./Nangate45/Nangate45.lef
read_lef ./Nangate45/Nangate45_stdcell.lef
read_def ./aes_nangate45_placed.def    # ← needs placed DEF, not just Verilog
read_sdc ./aes_nangate45.sdc
unset_dont_use *LOGIC*

set_wire_rc -layer metal3              # ← NEW: enable RC estimation
estimate_parasitics -placement         # ← NEW: placement-based parasitics

puts "-- Before --"
report_wns
report_tns

puts "-- After restructure_iterative --"
restructure_iterative \
  -liberty_file ./Nangate45/Nangate45_typ.lib \
  -target timing \
  -iters 5 \
  -seed 1 \
  -temp 0.5 \
  -initial_ops 4 \
  -work_dir /tmp

report_wns
report_tns
```

**Alternative if `aes_nangate45_placed.def` does not exist:** Keep test at Stage 1 but
update golden file to match the new multi-endpoint extraction and worstSlack output.

### Test 2: Add `gcd_iterative` (new — for placed design with parasitics)

Model after `gcd_restructure.py` which already uses `gcd_placed.def` + `estimate_parasitics -placement`.

**`src/rmp/test/gcd_iterative.py`:**
```python
from openroad import Design, Tech
import helpers
import rmp_aux

tech = Tech()
tech.readLiberty("Nangate45/Nangate45_typ.lib")
tech.readLef("Nangate45/Nangate45.lef")

design = helpers.make_design(tech)
design.readDef("gcd_placed.def")
design.evalTclString("read_sdc gcd.sdc")
design.evalTclString("set_wire_rc -layer metal3")
design.evalTclString("estimate_parasitics -placement")
design.evalTclString("report_worst_slack")

rmp_aux.restructure_iterative(
    design,
    liberty_file_name="Nangate45/Nangate45_typ.lib",
    target="timing",
    iters=5,
    seed=1,
    temperature=0.5,
    initial_ops=4,
    workdir_name="results/python/gcd_iterative",
)

design.evalTclString("report_worst_slack")
design.evalTclString("report_tns")
```

**`src/rmp/test/gcd_iterative.ok`:** Generate by running the test after implementation.

**Register in `CMakeLists.txt`:** Add `gcd_iterative` to `or_integration_tests`.  
**Register in `BUILD`:** Add `gcd_iterative` to `COMPULSORY_TESTS` and `LONG_RUNNING_TESTS`.

### Golden file regeneration

After implementation, regenerate `aes_iterative.ok`:
```bash
cd src/rmp/test
openroad -no_splash -exit aes_iterative_nan45.tcl > aes_iterative.ok 2>&1
```

---

## 11. Implementation checklist

### Pre-implementation verification
- [ ] Confirm `Abc_FrameReplaceCurrentNetwork(frame, ntk)` exists in ABC headers (`base/main/abcapis.h` or `base/main/main.h`)
- [ ] Confirm `Abc_FrameReadNtk(frame)` returns current network after command execution
- [ ] Confirm `Abc_NtkToLogic(mapped_ntk)` produces a logic network suitable for strash
- [ ] Verify `cut` is already a link dependency in `src/rmp/src/CMakeLists.txt`
- [ ] Verify `rmp_aux` Python wrapper exposes `restructure_iterative` (check `src/rmp/src/MakeRestructure.cc` or equivalent)

### Phase 1: Multi-endpoint extraction
- [ ] Add includes to `iterative_restructure.h`
- [ ] Add `abc_library_` and `logic_cut_` members
- [ ] Replace `r_->getBlob(max_depth)` block in `run()` with `GetEndpoints` + `AbcLibraryFactory` + `LogicExtractorFactory`
- [ ] Add STA preamble calls (`ensureGraph`, `ensureLevelized`, `searchPreamble`, `ensureClkNetwork`)
- [ ] Compile and confirm no errors
- [ ] Temporarily keep old BLIF-based `evaluate()` to verify extraction works

### Phase 2: In-memory pipeline
- [ ] Implement `buildCommandString()` in `iterative_restructure.cpp`
- [ ] Rewrite `evaluate()` to use in-memory pipeline + ECO + `worstSlack`
- [ ] Rewrite `commit()` to use in-memory pipeline without undoEco
- [ ] Remove `writeAbcScript()`, `parseAbcDelay()`, stdout redirect code
- [ ] Remove now-unnecessary includes (`fcntl.h`, `unistd.h`, `fstream`, `cut/blif.h`)

### Phase 3: Scoring update
- [ ] Update log messages in `run()` from "-delay" to "worst_slack"
- [ ] Update `aes_iterative.ok` golden file
- [ ] Verify SA convergence: best score should be ≥ initial score (or close)

### Phase 4: Tests
- [ ] Update or confirm `aes_iterative_nan45.tcl` test still passes
- [ ] Add `gcd_iterative.py` and `gcd_iterative.ok`
- [ ] Update `CMakeLists.txt` with new test
- [ ] Update `BUILD` with new test (add to `COMPULSORY_TESTS` + `LONG_RUNNING_TESTS`)
- [ ] Run `clang-format -i src/rmp/src/iterative_restructure.cpp src/rmp/src/iterative_restructure.h`
- [ ] Run full rmp regression: `ctest -R rmp -V`

---

## 12. Known gotchas and traps

### ABC header include order — CRITICAL
```cpp
// MUST be in this exact order. Reversing causes compilation errors.
#include "misc/util/abc_global.h"   // FIRST
#include "base/main/abcapis.h"      // SECOND
```

### `Abc_FrameReplaceCurrentNetwork` ownership
ABC takes ownership of the network passed to `ReplaceCurrentNetwork`. Do NOT
call `Abc_NtkDelete` on it after. Use `logic_ntk.release()` when passing.

### `Abc_FrameReadNtk` may return borrowed pointer
The network returned by `Abc_FrameReadNtk` is owned by the frame. Do NOT delete it.
Pass it directly to `InsertMappedAbcNetwork`.

### `worstSlack` requires up-to-date timing graph
After `InsertMappedAbcNetwork` modifies the netlist, call `estimateWireParasitics()`
before reading slack. If STA delays are not recomputed, slack will be stale.
The `estimateWireParasitics()` call (via `r_->estimate_parasitics_`) triggers delay
recalculation for the modified nets.

### ECO and timing state interaction
Between `beginEco` and `endEco`, the STA graph may be in a partially-invalidated state.
The pattern from `slack_tuning_strategy.cpp` is:
```
beginEco → RunGia → endEco → measure slack → undoEco
```
Always call `endEco` before measuring slack.

### `undoEco` scope
`undoEco` rolls back ALL ODB changes made after the matching `beginEco`.
Do NOT hold any raw pointers to ODB objects created within the ECO scope after
`undoEco` — those objects are deleted.

### Persistent `abc_library_` / `logic_cut_` across iterations
Both `abc_library_` and `logic_cut_` are built once in `run()` and reused by every
`evaluate()` call. They must NOT be modified during evaluation. `BuildMappedAbcNetwork`
reads from `logic_cut_` but does not modify it.

### `Abc_Start` / `Abc_Stop` per iteration vs persistent frame
Currently called per iteration. If switching to a persistent frame:
- Call `Abc_Start()` once before the SA loop
- Call `Abc_Stop()` once after
- RISK: ABC's frame accumulates internal state across iterations that may affect results.
  Test carefully if this optimization is made.

### `clang-format` rules
**DO NOT** run `clang-format` on `*.i` files or anything under `src/sta/`.
Only format `src/rmp/src/iterative_restructure.{h,cpp}`.

### Git commit
Always use `git commit -s` (DCO sign-off required by OpenROAD project rules).

---

## 13. Files to change — summary

| File | Change type | Description |
|------|-------------|-------------|
| `src/rmp/src/iterative_restructure.h` | Modify | New includes, new members, remove old private methods |
| `src/rmp/src/iterative_restructure.cpp` | Modify | Phases 1-3: new run(), evaluate(), commit() |
| `src/rmp/test/aes_iterative_nan45.tcl` | Modify | Add `set_wire_rc` + `estimate_parasitics -placement` (or accept Stage 1) |
| `src/rmp/test/aes_iterative.ok` | Regenerate | Golden file will change (new extraction + scoring) |
| `src/rmp/test/gcd_iterative.py` | Create new | Python test with placed DEF + parasitics |
| `src/rmp/test/gcd_iterative.ok` | Create new | Generate by running the test |
| `src/rmp/test/CMakeLists.txt` | Modify | Add `gcd_iterative` |
| `src/rmp/test/BUILD` | Modify | Add `gcd_iterative` to `COMPULSORY_TESTS` + `LONG_RUNNING_TESTS` |

**Files NOT to change:**
- `src/rmp/src/Restructure.cpp` — no changes needed, `IterativeRestructure` uses friend access
- `src/rmp/src/Restructure.h` — no changes needed
- `src/rmp/src/OpenROAD.i` / Tcl command registration — `restructure_iterative` Tcl command stays unchanged
- `src/rmp/src/CMakeLists.txt` — only if `cut` library not already a dependency

---

## 14. Reference code patterns to follow

### Exact RunGia pattern (from `src/rmp/src/gia.cpp`)

```cpp
// This is the proven in-memory ABC pipeline pattern in OpenROAD.
// Our implementation must follow the same structure.

// 1. Disable incremental timing (important!)
sta->graphDelayCalc()->delaysInvalid();
sta->search()->arrivalsInvalid();
sta->search()->endpointsInvalid();

// 2. Build cut
cut::LogicExtractorFactory logic_extractor(sta, logger);
for (sta::Vertex* v : candidate_vertices) {
  logic_extractor.AppendEndpoint(v);
}
cut::LogicCut cut = logic_extractor.BuildLogicCut(abc_library);

// 3. Build starting mapped network
auto mapped = cut.BuildMappedAbcNetwork(abc_library, network, logger);

// 4. Extract library and install in frame
auto* library = static_cast<abc::Mio_Library_t*>(mapped->pManFunc);
abc::Abc_FrameSetLibGen(library);

// 5. Convert to logic network
auto logic_ntk = WrapUnique(abc::Abc_NtkToLogic(mapped.get()));
logic_ntk->pManFunc = library;

// 6. Run optimization (in gia.cpp: GIA ops, in our case: AIG ops via frame)
// ... ABC operations ...

// 7. Stitch back
cut.InsertMappedAbcNetwork(result, abc_library, network, name_generator, logger);
```

### Exact ECO + worstSlack pattern (from `src/rmp/src/slack_tuning_strategy.cpp`)

```cpp
// SolutionSlack::Evaluate — exact pattern to replicate in our evaluate()

auto block = sta->db()->getChip()->getBlock();
odb::dbDatabase::beginEco(block);

// ... modify netlist (RunGia / InsertMappedAbcNetwork) ...

odb::dbDatabase::endEco(block);

// Measure slack (timing updates automatically after endEco)
sta::Slack worst_slack;
sta::Vertex* worst_vertex = nullptr;
sta->worstSlack(corner, sta::MinMax::max(), worst_slack, worst_vertex);

odb::dbDatabase::undoEco(block);

return worst_slack;
```

---

## 15. Background: why this matters

**Pre-implementation state:** `restructure_iterative` uses ABC's internal delay model
(no parasitics) and optimizes a single-endpoint cone. Results look good in isolation but:
1. Other timing paths sharing logic with the optimized cone can worsen
2. TNS can increase even when WNS decreases slightly
3. Reported WNS is in ABC's unit system, not directly comparable to OpenSTA ns

**Post-implementation state:**
1. All violating endpoints contribute to the extracted cone (shared logic gets a unified
   view of all constraints it needs to satisfy simultaneously)
2. `worstSlack` from OpenSTA uses the actual loaded parasitics (placement, GR, or
   extracted — whatever was set up before calling `restructure_iterative`)
3. The SA optimizer directly minimizes the same metric that will be reported after PnR
4. Architecture is consistent with `restructure_annealing` and `restructure_genetic`
