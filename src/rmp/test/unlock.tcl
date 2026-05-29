set db [ord::get_db]
set chip [$db getChip]
set block [$chip getBlock]
set insts [$block getInsts]
set unlocked_count 0

foreach inst $insts {
    if { [$inst getPlacementStatus] == "FIRM" } {
        $inst setPlacementStatus "PLACED"
        incr unlocked_count
    }
}

puts "Successfully unlocked $unlocked_count instances."