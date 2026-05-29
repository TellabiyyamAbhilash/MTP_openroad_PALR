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
read_def ./aes_cipher_top_best_after_rungia_20260505_055149.def
read_sdc ./aes_final.sdc

# --- Step 1: Lock all existing placed cells ---
set db [ord::get_db]
set chip [$db getChip]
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

# --- Step 3: Detailed placement WHILE existing cells are still FIRM ---
detailed_placement
puts "Placement done."

# --- Step 4: NOW unlock existing cells ---
set unlocked_count 0
foreach inst $insts {
    if { [$inst getPlacementStatus] == "FIRM" } {
        $inst setPlacementStatus "PLACED"
        incr unlocked_count
    }
}
puts "Unlocked $unlocked_count instances."

# --- Step 5: Incremental Global Route (preserve existing routes) ---
global_route -incremental
puts "Incremental global route done."

# --- Step 6: Detailed Route ---
detailed_route -output_drc ./eco_drc.rpt
puts "Detailed route done."

# --- Step 7: Timing check AFTER routing ---
estimate_parasitics -global_routing
report_wns
report_tns

# --- Step 8: Repair timing ---
repair_timing

# --- Step 9: Re-place and re-route after repair_timing inserts buffers ---
global_placement -incremental
detailed_placement
global_route -incremental
detailed_route -output_drc ./eco_post_repair_drc.rpt

# --- Step 10: Final timing check ---
estimate_parasitics -global_routing
report_wns
report_tns


