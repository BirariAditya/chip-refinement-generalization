# Find movable single-input inverters on violating paths with two point-to-point
# signal nets. Use pin locations from the loaded placement. All coordinates are DBU.
report_checks -path_delay max -group_count 1000 -endpoint_count 1 -slack_max 0 \
  -format full > "$out/repeater_paths.rpt"
set f [open "$out/repeater_paths.rpt"]
set inverters {}
while {[gets $f line] >= 0} {
  if {[regexp {\s([^[:space:]]+)/[^/[:space:]]+\s+\(INV_[^)]*\)\s*$} $line -> name]} {
    dict set inverters $name 1
  }
}
close $f

proc repeater_neighbor {pin} {
  set net [$pin getNet]
  if {$net eq "NULL" || [$net getSigType] ne "SIGNAL" || [llength [$net getBTerms]]} {return {}}
  set terms [$net getITerms]
  if {[llength $terms] != 2} {return {}}
  foreach other $terms {
    if {[[$other getInst] getName] eq [[$pin getInst] getName]} {continue}
    if {[$other getIoType] eq [$pin getIoType]} {return {}}
    lassign [$other getAvgXY] valid x y
    lassign [$pin getAvgXY] own_valid px py
    if {$valid && $own_valid} {return [list [$net getName] $x $y $px $py]}
  }
  return {}
}

set f [open "$out/repeaters.tsv" w]
puts $f "inst\tx\ty\tin_net\tdriver_x\tdriver_y\ta_x\ta_y\tout_net\tsink_x\tsink_y\to_x\to_y"
foreach name [lsort [dict keys $inverters]] {
  set inst [$block findInst $name]
  if {$inst eq "NULL" || [$inst getPlacementStatus] ne "PLACED"} {continue}
  set a [$inst findITerm a]
  set o [$inst findITerm o]
  if {$a eq "NULL" || $o eq "NULL"} {continue}
  set up [repeater_neighbor $a]
  set down [repeater_neighbor $o]
  if {![llength $up] || ![llength $down] || [lindex $up 0] eq [lindex $down 0]} {continue}
  set box [$inst getBBox]
  puts $f [join [list $name [$box xMin] [$box yMin] {*}$up {*}$down] "\t"]
}
close $f
