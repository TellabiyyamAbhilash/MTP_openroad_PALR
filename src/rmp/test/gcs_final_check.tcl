source "helpers.tcl"
define_corners fast slow

# --- Read Libraries ---
foreach f {
  ./asap7/asap7sc7p5t_AO_RVT_SS_nldm_211120.lib.gz
  ./asap7/asap7sc7p5t_INVBUF_RVT_SS_nldm_220122.lib.gz
  ./asap7/asap7sc7p5t_OA_RVT_SS_nldm_211120.lib.gz
  ./asap7/asap7sc7p5t_SEQ_RVT_SS_nldm_220123.lib
  ./asap7/asap7sc7p5t_SIMPLE_RVT_SS_nldm_211120.lib.gz
} { read_liberty -corner slow $f }

foreach f {
  ./asap7/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib.gz
  ./asap7/asap7sc7p5t_INVBUF_RVT_FF_nldm_220122.lib.gz
  ./asap7/asap7sc7p5t_OA_RVT_FF_nldm_211120.lib.gz
  ./asap7/asap7sc7p5t_SEQ_RVT_FF_nldm_220123.lib
  ./asap7/asap7sc7p5t_SIMPLE_RVT_FF_nldm_211120.lib.gz
} { read_liberty -corner fast $f }

read_lef ./asap7/asap7_tech_1x_201209.lef
read_lef ./asap7/asap7sc7p5t_28_R_1x_220121a.lef
read_def ./gcd_initial_eval_2_after_RunGia.def
read_sdc ./gcd_final.sdc

# --- Step 1: Lock all existing placed cells ---
set db    [ord::get_db]
set chip  [$db getChip]
set block [$chip getBlock]
set insts [$block getInsts]

set fixed_count 0
foreach inst $insts {
    if { [$inst isPlaced] } {
        $inst setPlacementStatus "FIRM"
        incr fixed_count
    }
}
puts "Locked $fixed_count existing instances."

# --- Step 2: Place the ECO cells (sitting at 0,0) ---
global_placement -incremental
puts "Global placement done."

# --- Step 3: Detailed placement WHILE existing cells still FIRM ---
detailed_placement
puts "Detailed placement done."

# --- Step 4: Unlock existing cells ---
set unlocked_count 0
foreach inst $insts {
    if { [$inst getPlacementStatus] == "FIRM" } {
        $inst setPlacementStatus "PLACED"
        incr unlocked_count
    }
}
puts "Unlocked $unlocked_count instances."

# --- Step 5: CLEAR all existing routes from DEF ---
#     Critical: old routes conflict with new placement → causes pin not visited
set cleared_count 0
foreach net [$block getNets] {
    set wire [$net getWire]
    if { $wire != "NULL" } {
        odb::dbWire_destroy $wire
        incr cleared_count
    }
}
puts "Cleared routes on $cleared_count nets."

# --- Step 6: Fresh Global Route on clean slate ---
global_route \
    -congestion_iterations 50 \
    -verbose
puts "Global route done."

# --- Step 7: Detailed Route ---
detailed_route -output_drc ./eco_drc.rpt
puts "Detailed route done."

# --- Step 8: Timing check after routing ---
estimate_parasitics -global_routing
puts "=== Timing Report BEFORE repair ==="
report_wns
report_tns

# --- Step 9: Repair timing ---
repair_timing
puts "Timing repair done."

# --- Step 10: Re-place and re-route after repair_timing inserts buffers ---
global_placement -incremental
detailed_placement

global_route \
    -congestion_iterations 50 \
    -verbose
detailed_route -output_drc ./eco_post_repair_drc.rpt
puts "Post-repair route done."

# --- Step 11: Final timing check ---
estimate_parasitics -global_routing
puts "=== Timing Report AFTER repair ==="
report_wns
report_tns