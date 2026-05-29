source "helpers.tcl"

define_corners fast slow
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
read_def ./6_final.def
read_verilog ./6_final.v
link_design gcd
read_sdc ./6_final.sdc
read_spef ./6_final.spef

puts "BASELINE"
report_wns
report_tns

set t0 [clock milliseconds]
resynth_annealing -corner fast -seed 42 -iters 150
set elapsed [expr {[clock milliseconds] - $t0}]

puts "AFTER"
report_wns
report_tns
puts "TIMING: ${elapsed} ms"
