# OpenROAD global-route + STA evaluation of one placed ICCAD 2015 Superblue design.
#
# Inputs come from environment variables so every run records the same settings:
#   DESIGN        top module, e.g. superblue4
#   TECH_LEF      LEF patched by prepare_openroad_inputs.py (cut layers + default vias)
#   PLACED_DEF    placed DEF with undeclared-layer TRACKS removed
#   VERILOG SDC LIB_LATE (LIB_EARLY is accepted but unused; see read_liberty below)
#   OUT_DIR       output directory
#   SIGNAL_LAYERS e.g. metal2-metal6 (metal2-metal4 for superblue18)
#   LAYER_ADJ     global-route capacity reduction on signal layers (default 0.5)
#   WIRE_R_KOHM_PER_UM / WIRE_C_FF_PER_UM  ICCAD 2015 wire model in Liberty units
#                 (DREAMPlace config: 2.535 ohm/um, 0.16 fF/um -> 0.002535, 0.16)
#
# Stage definitions: clocks are ideal, there is no buffering, resizing, CTS or detailed
# routing. Macros and IOs stay where the DEF puts them. Timing is reported twice: with
# placement-estimated parasitics and with global-route parasitics. Setup only, Late corner.

proc env_or {name default} {
  if {[info exists ::env($name)] && $::env($name) ne ""} { return $::env($name) }
  return $default
}

set design   $::env(DESIGN)
set out      $::env(OUT_DIR)
set layers   [env_or SIGNAL_LAYERS metal2-metal6]
set adj      [env_or LAYER_ADJ 0.5]
set wire_r   [env_or WIRE_R_KOHM_PER_UM 0.002535]
set wire_c   [env_or WIRE_C_FF_PER_UM 0.16]
# FastRoute congestion (rip-up) iterations; 50 is the OpenROAD default. On superblue4 each
# iteration takes ~25 min single-threaded and past iteration 20 the "hard benchmark" extra
# run starts, so a bounded value is offered as a faster fixed protocol.
set cong_it  [env_or CONGESTION_ITERATIONS 50]
file mkdir $out

proc metric {key value} {
  set f [open "$::out/metrics.tcl.txt" a]
  puts $f "$key\t$value"
  close $f
}
file delete -force "$out/metrics.tcl.txt"
metric settings.signal_layers $layers
metric settings.layer_adjustment $adj
metric settings.wire_r_kohm_per_um $wire_r
metric settings.wire_c_ff_per_um $wire_c
metric settings.congestion_iterations $cong_it

# Early and Late Liberty both declare library "contest", so OpenSTA refuses the second one
# (STA-0053). Setup WNS/TNS use the Late corner only; hold is not reported.
# Liberty must be read before the LEF: with LEF first, OpenROAD bfd0102d7 (and f12e2f474)
# segfaults in VerilogReader::makeModuleInst at the first DFF instance of the netlist.
read_liberty $::env(LIB_LATE)
read_lef $::env(TECH_LEF)
read_verilog $::env(VERILOG)
link_design $design
# The contest DEFs carry no NETS; connectivity comes from the Verilog above and the DEF
# supplies die, rows, tracks, pins and component locations.
read_def -floorplan_initialize $::env(PLACED_DEF)
read_def -incremental $::env(PLACED_DEF)
read_sdc $::env(SDC)

catch {metric tool.openroad_version [ord::openroad_version]}
set block [ord::get_db_block]
set unplaced 0
foreach inst [$block getInsts] {
  if {![$inst isPlaced]} { incr unplaced }
}
metric design.instances [llength [$block getInsts]]
metric design.nets [llength [$block getNets]]
metric design.unplaced_instances $unplaced
if {$unplaced > 0} { error "$unplaced instances have no placement after read_def" }

set_wire_rc -signal -resistance $wire_r -capacitance $wire_c
set_wire_rc -clock  -resistance $wire_r -capacitance $wire_c
foreach layer [[[ord::get_db] getTech] getLayers] {
  if {[$layer getType] eq "ROUTING"} {
    set_layer_rc -layer [$layer getName] -resistance $wire_r -capacitance $wire_c
  } elseif {[$layer getType] eq "CUT"} {
    set_layer_rc -via [$layer getName] -resistance 0
  }
}

proc report_timing_stage {stage} {
  # OpenSTA returns seconds.
  metric $stage.wns_ps [expr {[sta::worst_slack_cmd max] * 1e12}]
  metric $stage.tns_ps [expr {[sta::total_negative_slack_cmd max] * 1e12}]
  # Newer OpenSTA has endpoint_violation_count; older builds (e.g. the 2022 litex-hub
  # OpenROAD) do not, so count VIOLATED rows of an endpoint slack report instead.
  if {[llength [info commands sta::endpoint_violation_count]]} {
    metric $stage.violating_endpoints [sta::endpoint_violation_count max]
  } else {
    report_checks -path_delay max -group_count 10000000 -endpoint_count 1       -slack_max 0 -format end > "$::out/$stage.violators.rpt"
    set f [open "$::out/$stage.violators.rpt"]
    set n [regexp -all -line {\(VIOLATED\)\s*$} [read $f]]
    close $f
    metric $stage.violating_endpoints $n
  }
  report_checks -path_delay max -group_count 5 -format full_clock_expanded \
    > "$::out/$stage.worst_paths.rpt"
}

estimate_parasitics -placement
report_timing_stage placement_parasitics

if {[env_or EXTRACT_REPEATERS 0]} {
  source [file join $::env(FLOW_DIR) extract_repeaters.tcl]
  metric status repeater_extraction_complete
  exit
}

# Allow inexpensive comparisons of alternative cell placements before routing.
if {[env_or PLACEMENT_STA_ONLY 0]} {
  metric status placement_sta_complete
  exit
}

# Regulator guidance (timing/congestion mask inputs) stops before global routing.
if {[env_or GUIDANCE_OUT ""] ne ""} {
  # OpenROAD's [info script] is not a usable path here, so the wrapper passes FLOW_DIR.
  source [file join [env_or FLOW_DIR [file dirname [info script]]] extract_guidance.tcl]
  metric status guidance_complete
  exit
}

set_routing_layers -signal $layers
set_global_routing_layer_adjustment $layers $adj
global_route -congestion_iterations $cong_it -allow_congestion -verbose
estimate_parasitics -global_routing
report_timing_stage global_route_parasitics

write_guides "$out/$design.guide"
write_db "$out/$design.odb"
metric status complete
