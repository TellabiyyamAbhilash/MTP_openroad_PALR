source "helpers.tcl"

read_liberty ./Nangate45/Nangate45_typ.lib
read_lef ./Nangate45/Nangate45.lef
read_lef ./Nangate45/Nangate45_stdcell.lef
read_verilog ./aes_nangate45.v
link_design aes_cipher_top
read_sdc ./aes_nangate45.sdc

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
  -liberty_file ./Nangate45/Nangate45_typ.lib \
  -target timing \
  -iters 100 \
  -seed 40 \
  -temp 1.5 \
  -initial_ops 10 \
  -work_dir /tmp

report_wns
report_tns
report_violation_count