source "helpers.tcl"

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
read_verilog ./aes_asap7.v
link_design aes
read_sdc ./aes_asap7.sdc


# Unset dont use for tie cells
unset_dont_use *LOGIC*

# --- Custom Procedure to count Setup Violations ---
proc report_violation_count {} {
    # Fix 1: Use the updated -group_path_count flag
    set paths [find_timing_paths -slack_max 0.0 -group_path_count 100000 -path_delay max]
    
    array set endpoints {}
    foreach path $paths {
        # Fix 2: Use the 'pin' method, and use the raw SWIG pointer as the unique key
        set ep [$path pin]
        set endpoints($ep) 1
    }
    
    set count [array size endpoints]
    puts "Violating endpoints count: $count"
}
# --------------------------------------------------

puts "-- Before --\n"
report_wns
report_tns
report_violation_count

puts "-- After restructure_iterative --\n"
restructure_iterative \
  -liberty_file ./asap7/asap7_merged_SS.lib \
  -target timing \
  -iters 5 \
  -seed 1 \
  -temp 0.5 \
  -initial_ops 4 \
  -work_dir /tmp

report_wns
report_tns
report_violation_count
