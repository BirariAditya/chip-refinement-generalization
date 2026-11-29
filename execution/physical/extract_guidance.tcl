# Dump the inputs of the regulator's timing and congestion masks from a loaded, timed
# design (sourced by flow_superblue.tcl after placement-parasitics STA when GUIDANCE_OUT
# is set). Writes three tab-separated files to $GUIDANCE_OUT:
#   nets.tsv         net, pin count, bbox (dbu) of every SIGNAL net with >= 2 pins
#   macro_pins.tsv   for every instance at least as large as the MACRO_COUNT-th largest
#                    (MaskRegulate's macro set): inst, pin, net, net pin count, setup
#                    slack (ps, "nan" if untimed), pin centre and instance lower-left
#                    (dbu), bbox of the net's other pins (dbu)
#   design.tsv       WNS (ps) and the slack API that was used

set gout $::env(GUIDANCE_OUT)
file mkdir $gout
set macro_count [env_or MACRO_COUNT 512]

proc iterm_xy {iterm} {
  set xy [$iterm getAvgXY]
  if {[lindex $xy 0]} { return [lrange $xy 1 2] }
  set box [[$iterm getInst] getBBox]
  return [list [expr {([$box xMin] + [$box xMax]) / 2}] [expr {([$box yMin] + [$box yMax]) / 2}]]
}

proc bterm_xy {bterm} {
  set xy [$bterm getFirstPinLocation]
  if {[lindex $xy 0]} { return [lrange $xy 1 2] }
  return {}
}

# User (Liberty) time units to seconds; the contest Liberty uses 1 ps if time_ui_sta is absent.
proc ui_to_s {v} {
  if {[catch {set s [sta::time_ui_sta $v]}]} { return [expr {$v * 1e-12}] }
  return $s
}

# Pin slack: OpenSTA's pin property slack_max is in user (Liberty) time units; convert to
# seconds with time_ui_sta, then to ps. Unconstrained pins report INF or ~1e30.
proc pin_slack_ps {name} {
  if {[catch {set s [get_property [get_pins $name] slack_max]}] || ![string is double -strict $s]} {
    return nan
  }
  set ps [expr {[ui_to_s $s] * 1e12}]
  if {abs($ps) > 1e9} { return nan }
  return $ps
}

set f [open "$gout/nets.tsv" w]
puts $f "net\tpins\txmin\tymin\txmax\tymax"
foreach net [$block getNets] {
  if {[$net getSigType] ne "SIGNAL"} { continue }
  set xs {}; set ys {}
  foreach it [$net getITerms] { lassign [iterm_xy $it] x y; lappend xs $x; lappend ys $y }
  foreach bt [$net getBTerms] {
    set xy [bterm_xy $bt]
    if {[llength $xy]} { lappend xs [lindex $xy 0]; lappend ys [lindex $xy 1] }
  }
  if {[llength $xs] < 2} { continue }
  puts $f "[$net getName]\t[llength $xs]\t[tcl::mathfunc::min {*}$xs]\t[tcl::mathfunc::min {*}$ys]\t[tcl::mathfunc::max {*}$xs]\t[tcl::mathfunc::max {*}$ys]"
}
close $f

set areas {}
foreach inst [$block getInsts] {
  set m [$inst getMaster]
  lappend areas [expr {wide([$m getWidth]) * [$m getHeight]}]
}
set areas [lsort -integer -decreasing $areas]
set threshold [lindex $areas [expr {min($macro_count, [llength $areas]) - 1}]]

set f [open "$gout/macro_pins.tsv" w]
puts $f "inst\tpin\tnet\tnet_pins\tslack_ps\tpin_x\tpin_y\tinst_x\tinst_y\txmin\tymin\txmax\tymax"
set n_macros 0
foreach inst [$block getInsts] {
  set m [$inst getMaster]
  if {wide([$m getWidth]) * [$m getHeight] < $threshold} { continue }
  incr n_macros
  set box [$inst getBBox]
  foreach it [$inst getITerms] {
    set net [$it getNet]
    if {$net eq "NULL" || [$net getSigType] ne "SIGNAL"} { continue }
    lassign [iterm_xy $it] px py
    set xs {}; set ys {}
    foreach o [$net getITerms] {
      if {[$o getInst] eq $inst} { continue }
      lassign [iterm_xy $o] x y; lappend xs $x; lappend ys $y
    }
    foreach bt [$net getBTerms] {
      set xy [bterm_xy $bt]
      if {[llength $xy]} { lappend xs [lindex $xy 0]; lappend ys [lindex $xy 1] }
    }
    if {![llength $xs]} { continue }
    set pin "[$inst getName]/[[$it getMTerm] getName]"
    puts $f "[$inst getName]\t[[$it getMTerm] getName]\t[$net getName]\t[expr {[llength $xs] + 1}]\t[pin_slack_ps $pin]\t$px\t$py\t[$box xMin]\t[$box yMin]\t[tcl::mathfunc::min {*}$xs]\t[tcl::mathfunc::min {*}$ys]\t[tcl::mathfunc::max {*}$xs]\t[tcl::mathfunc::max {*}$ys]"
  }
}
close $f

set f [open "$gout/design.tsv" w]
puts $f "wns_ps\t[expr {[sta::worst_slack_cmd max] * 1e12}]"
puts $f "macro_area_threshold_dbu2\t$threshold"
puts $f "macros_dumped\t$n_macros"
puts $f "time_ui_unit_s\t[ui_to_s 1]"
close $f
