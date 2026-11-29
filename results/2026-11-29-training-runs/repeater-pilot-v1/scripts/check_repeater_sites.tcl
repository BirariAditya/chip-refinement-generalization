# Geometry-only audit of edited instances using the actual OpenDB master transforms.
# TECH_LEF and PLACED_DEF are the prepared post-edit files. REPEATER_PINS is the
# pre-edit extractor TSV and EXPECTED_MOVES is the count from balance_repeaters.py.
read_lef $::env(TECH_LEF)
read_def $::env(PLACED_DEF)
set block [ord::get_db_block]
set bin_size [expr {25 * [$block getDbUnitsPerMicron]}]
set bins {}
set f [open $::env(REPEATER_PINS)]
gets $f
set moved 0
while {[gets $f line] >= 0} {
  lassign [split $line "\t"] name x y
  set inst [$block findInst $name]
  set box [$inst getBBox]
  set lx [$box xMin]; set ly [$box yMin]; set ux [$box xMax]; set uy [$box yMax]
  if {$lx == $x && $ly == $y} {continue}
  incr moved
  for {set i [expr {$lx/$bin_size}]} {$i <= ($ux-1)/$bin_size} {incr i} {
    for {set j [expr {$ly/$bin_size}]} {$j <= ($uy-1)/$bin_size} {incr j} {
      dict lappend bins [list $i $j] [list $name $lx $ly $ux $uy]
    }
  }
}
close $f
if {$moved != $::env(EXPECTED_MOVES)} {error "Expected $::env(EXPECTED_MOVES) moved cells, found $moved"}
set count 0
foreach inst [$block getInsts] {
  incr count
  set box [$inst getBBox]
  set lx [$box xMin]; set ly [$box yMin]; set ux [$box xMax]; set uy [$box yMax]
  for {set i [expr {$lx/$bin_size}]} {$i <= ($ux-1)/$bin_size} {incr i} {
    for {set j [expr {$ly/$bin_size}]} {$j <= ($uy-1)/$bin_size} {incr j} {
      set key [list $i $j]
      if {![dict exists $bins $key]} {continue}
      foreach b [dict get $bins $key] {
        lassign $b target x0 y0 x1 y1
        if {$lx < $x1 && $ux > $x0 && $ly < $y1 && $uy > $y0 && [$inst getName] ne $target} {
          error "Edited cell $target overlaps [$inst getName]"
        }
      }
    }
  }
}
puts "verified_instances=$count moved=$moved overlaps_with_moved=0"
