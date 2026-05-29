###############################################################################
# Created by write_sdc
###############################################################################
current_design sasc_top
###############################################################################
# Timing Constraints
###############################################################################
create_clock -name core_clock -period 0.3000 [get_ports {clk}]
set_propagated_clock [get_clocks {core_clock}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {cts_i}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[0]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[1]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[2]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[3]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[4]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[5]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[6]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din_i[7]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {re_i}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {rst}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {rxd_i}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {sio_ce}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {sio_ce_x4}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {we_i}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[0]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[1]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[2]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[3]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[4]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[5]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[6]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout_o[7]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {empty_o}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {full_o}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {rts_o}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {txd_o}]
###############################################################################
# Environment
###############################################################################
###############################################################################
# Design Rules
###############################################################################
