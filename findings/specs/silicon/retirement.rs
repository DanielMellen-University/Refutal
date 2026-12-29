// Standalone projection of Silicon kernel cmd_kill's live-slot update.
// Source: Silicon 8a086280e902f0850cf5536b324b686189d775d4 src/kernel.rs.
// `id` is the u64 result used by the guard after decimal parsing; this
// does not model parsing, the console output, or already saved stacks.

fn retire(live: u8, id: u64) -> (bool, u8) {
    if id == 0 || id >= 4 {
        return (false, live);
    }
    let slot = 1_u8 << id;
    if live & slot == 0 {
        return (false, live);
    }
    (true, live & !slot)
}

#[cfg(kani)]
#[kani::proof]
fn retirement_only_clears_requested_live_worker() {
    let live: u8 = kani::any();
    let id: u64 = kani::any();
    kani::assume(live <= 0b1111 && live & 1 == 1);
    let (retired, after) = retire(live, id);
    let expected_slot = match id {
        1 => 0b0010,
        2 => 0b0100,
        3 => 0b1000,
        _ => 0,
    };
    assert_eq!(retired, live & expected_slot != 0);
    assert_eq!(after, live & !expected_slot);
    assert_eq!(after & 1, 1);
    assert_eq!(after.count_ones() + u32::from(retired), live.count_ones());
}
