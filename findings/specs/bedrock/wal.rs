// Standalone model of src/recovery.rs, not a build of the Bedrock crate.
// A byte represents a whole page image. Valid records are assumed.
struct Write {
    committed: bool,
    before: u8,
    after: u8,
}

fn recover_page(disk: u8, writes: &[Write]) -> u8 {
    let mut page = disk;
    for write in writes {
        if write.committed {
            page = write.after;
        }
    }
    for (at, write) in writes.iter().enumerate().rev() {
        let later_commit = writes[at + 1..].iter().any(|later| later.committed);
        if !write.committed && !later_commit {
            page = write.before;
        }
    }
    page
}

fn recover_one(disk: u8, committed: bool, before: u8, after: u8) -> u8 {
    recover_page(disk, &[Write { committed, before, after }])
}

#[cfg(kani)]
#[kani::proof]
fn redo_committed_image() {
    let disk: u8 = kani::any();
    let before: u8 = kani::any();
    let after: u8 = kani::any();
    assert_eq!(recover_one(disk, true, before, after), after);
}

#[cfg(kani)]
#[kani::proof]
fn undo_noncommitted_image() {
    let disk: u8 = kani::any();
    let before: u8 = kani::any();
    let after: u8 = kani::any();
    // Both an explicit abort and an in-flight transaction use the undo path.
    assert_eq!(recover_one(disk, false, before, after), before);
}

#[cfg(kani)]
#[kani::proof]
fn undo_does_not_erase_a_later_commit() {
    let disk: u8 = kani::any();
    let before: u8 = kani::any();
    let aborted: u8 = kani::any();
    let committed: u8 = kani::any();
    let writes = [
        Write { committed: false, before, after: aborted },
        Write { committed: true, before, after: committed },
    ];
    assert_eq!(recover_page(disk, &writes), committed);
}

#[cfg(kani)]
#[kani::proof]
fn undo_restores_multiple_writes_in_reverse() {
    let disk: u8 = kani::any();
    let before: u8 = kani::any();
    let intermediate: u8 = kani::any();
    let after: u8 = kani::any();
    // Two page writes from one unfinished transaction, in log order.
    let writes = [
        Write { committed: false, before, after: intermediate },
        Write { committed: false, before: intermediate, after },
    ];
    assert_eq!(recover_page(disk, &writes), before);
}

#[cfg(kani)]
#[kani::proof]
fn repeat_recovery_keeps_the_committed_page() {
    let disk: u8 = kani::any();
    let starting: u8 = kani::any();
    let committed: u8 = kani::any();
    let later_pending: u8 = kani::any();
    let writes = [
        Write { committed: true, before: starting, after: committed },
        Write { committed: false, before: committed, after: later_pending },
    ];
    let recovered = recover_page(disk, &writes);
    assert_eq!(recovered, committed);
    // Closing an in-flight transaction as aborted does not change its
    // non-committed classification or add a page write.
    assert_eq!(recover_page(recovered, &writes), recovered);
}
