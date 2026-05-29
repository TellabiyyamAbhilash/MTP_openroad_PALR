###############################################################################
# Created by write_sdc
###############################################################################
current_design spi
###############################################################################
# Timing Constraints
###############################################################################
create_clock -name core_clock -period 0.3000 [get_ports {clk}]
set_propagated_clock [get_clocks {core_clock}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[0]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[1]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[2]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[3]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[4]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[5]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[6]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {din[7]}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {mosi}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {rst}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {sck}]
set_input_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {ss}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {done}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[0]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[1]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[2]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[3]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[4]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[5]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[6]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {dout[7]}]
set_output_delay 0.0300 -clock [get_clocks {core_clock}] -add_delay [get_ports {miso}]
###############################################################################
# Environment
###############################################################################
###############################################################################
# Design Rules
###############################################################################
