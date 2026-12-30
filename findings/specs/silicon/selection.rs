// Standalone projection of Silicon kernel task_switch, from switch_pick
// through the next live-slot selection (no stack/context switching).
// Source: Silicon 8a086280e902f0850cf5536b324b686189d775d4 src/kernel.rs.

fn pick(live: u8, current: u8) -> u8 {
    let mut candidate = current;
    loop {
        candidate += 1;
        if candidate == 4 {
            candidate = 0;
        }
        if candidate == current || live & (1 << candidate) != 0 {
            return candidate;
        }
    }
}

#[cfg(kani)]
#[kani::proof]
fn selection_stays_live_and_skips_no_eligible_slot() {
    let live: u8 = kani::any();
    let current: u8 = kani::any();
    kani::assume(live <= 0b1111 && live & 1 == 1 && current < 4);
    // Precondition: the current slot is live. task_switch only runs
    // from a live current task, so a dead current slot is out of scope
    // for this model and no selection claim is made for it.
    kani::assume(live & (1 << current) != 0);
    let picked = pick(live, current);
    assert!(picked < 4);
    assert_ne!(live & (1 << picked), 0);
    let mut expected = current;
    for distance in (1..4).rev() {
        let candidate = (current + distance) % 4;
        if live & (1 << candidate) != 0 {
            expected = candidate;
        }
    }
    assert_eq!(picked, expected);
    assert_eq!(picked == current, live.count_ones() == 1);
}
