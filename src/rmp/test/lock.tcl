set db [ord::get_db]
set chip [$db getChip]
set block [$chip getBlock]
set insts [$block getInsts]
set fixed_count 0

foreach inst $insts {
    if { [$inst isPlaced] } {
        # Using FIRM, which is the OpenDB API equivalent of DEF's FIXED
        $inst setPlacementStatus "FIRM"
        incr fixed_count
    }
}

puts "Successfully locked $fixed_count instances."