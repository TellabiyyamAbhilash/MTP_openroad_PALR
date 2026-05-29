source "helpers.tcl"

read_liberty Nangate45/Nangate45_typ.lib
read_lef Nangate45/Nangate45.lef
read_def gcd_placed.def
read_sdc gcd.sdc
# Tighten the clock so that some endpoints become violating, exercising the
# iterative restructure path (gcd.sdc's 2 ns clock leaves zero slack).
create_clock -name core_clock -period 0.5 [get_ports clk]

# Unset dont use for tie cells
unset_dont_use *LOGIC*

set_wire_rc -layer metal3
estimate_parasitics -placement

puts "-- Before --"
report_wns
report_tns

puts "-- After restructure_iterative --"
restructure_iterative \
  -liberty_file Nangate45/Nangate45_typ.lib \
  -target timing \
  -iters 5 \
  -seed 1 \
  -temp 0.5 \
  -initial_ops 4 \
  -work_dir [make_result_dir]

report_wns
report_tns
