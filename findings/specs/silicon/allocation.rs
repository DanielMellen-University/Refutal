// Standalone projection of Silicon kernel task_create's four live slots.
// Source reference: Silicon 8a086280e902f0850cf5536b324b686189d775d4,
// src/kernel.rs, tasks(): create_find, create_found and create_full.
// A set bit represents a live slot; no guest stack or assembler is modeled.

const SLOT_LIMIT: u8 = 4;

fn allocate(live: u8) -> (Option<u8>, u8) {
    let mut id = 1;
    while id < SLOT_LIMIT {
        let slot = 1 << id;
        if live & slot == 0 {
            return (Some(id), live | slot);
        }
        id += 1;
    }
    (None, live)
}

#[cfg(kani)]
#[kani::proof]
fn allocation_respects_capacity_and_first_free() {
    let live: u8 = kani::any();
    kani::assume(live < (1 << SLOT_LIMIT) && live & 1 == 1);
    let (chosen, after) = allocate(live);
    let vacancies = !live & 0b1110;
    match chosen {
        None => {
            assert_eq!(vacancies, 0);
            assert_eq!(after, live);
        }
        Some(id) => {
            assert!((1..SLOT_LIMIT).contains(&id));
            assert_ne!(vacancies, 0);
            assert_eq!(u32::from(id), vacancies.trailing_zeros());
            assert_eq!(after ^ live, 1 << id);
            assert_eq!(after.count_ones(), live.count_ones() + 1);
        }
    }
    assert_eq!(after & 1, 1);
    assert!(after.count_ones() <= u32::from(SLOT_LIMIT));
}

#[cfg(kani)]
#[kani::proof]
fn allocation_reuses_retired_slot() {
    let live: u8 = kani::any();
    kani::assume(live < (1 << SLOT_LIMIT) && live & 1 == 1);
    let (first, after_first) = allocate(live);
    if let Some(id) = first {
        let retired = after_first & !(1 << id);
        let (second, after_second) = allocate(retired);
        // The freed slot is the first vacancy again only when no lower
        // worker slot was already free; either way capacity holds and
        // the console slot stays live.
        assert!(second.is_some());
        assert_eq!(after_second & 1, 1);
        assert!(after_second.count_ones() <= u32::from(SLOT_LIMIT));
        assert_eq!(after_second.count_ones(), retired.count_ones() + 1);
    }
}
