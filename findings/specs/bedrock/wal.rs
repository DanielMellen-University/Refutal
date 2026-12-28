// Standalone model of src/recovery.rs, not a build of the Bedrock crate.
// A byte represents a whole page image. Valid records are assumed.
struct Write {
    page: u8,
    committed: bool,
    before: u8,
    after: u8,
}

fn recover_page(disk: u8, number: u8, writes: &[Write]) -> u8 {
    let mut page = disk;
    for write in writes {
        if write.page == number && write.committed {
            page = write.after;
        }
    }
    for (at, write) in writes.iter().enumerate().rev() {
        let later_commit = writes[at + 1..]
            .iter()
            .any(|later| later.page == number && later.committed);
        if write.page == number && !write.committed && !later_commit {
            page = write.before;
        }
    }
    page
}

fn recover_one(disk: u8, committed: bool, before: u8, after: u8) -> u8 {
    recover_page(disk, 0, &[Write { page: 0, committed, before, after }])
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
        Write { page: 0, committed: false, before, after: aborted },
        Write { page: 0, committed: true, before, after: committed },
    ];
    assert_eq!(recover_page(disk, 0, &writes), committed);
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
        Write { page: 0, committed: false, before, after: intermediate },
        Write { page: 0, committed: false, before: intermediate, after },
    ];
    assert_eq!(recover_page(disk, 0, &writes), before);
}

#[cfg(kani)]
#[kani::proof]
fn repeat_recovery_keeps_the_committed_page() {
    let disk: u8 = kani::any();
    let starting: u8 = kani::any();
    let committed: u8 = kani::any();
    let later_pending: u8 = kani::any();
    let writes = [
        Write { page: 0, committed: true, before: starting, after: committed },
        Write { page: 0, committed: false, before: committed, after: later_pending },
    ];
    let recovered = recover_page(disk, 0, &writes);
    assert_eq!(recovered, committed);
    // Closing an in-flight transaction as aborted does not change its
    // non-committed classification or add a page write.
    assert_eq!(recover_page(recovered, 0, &writes), recovered);
}

#[cfg(kani)]
#[kani::proof]
fn a_commit_on_another_page_does_not_suppress_undo() {
    let first_before: u8 = kani::any();
    let first_dirty: u8 = kani::any();
    let other_before: u8 = kani::any();
    let other_committed: u8 = kani::any();
    let writes = [
        Write { page: 0, committed: false, before: first_before, after: first_dirty },
        Write { page: 1, committed: true, before: other_before, after: other_committed },
    ];
    assert_eq!(recover_page(first_dirty, 0, &writes), first_before);
    assert_eq!(recover_page(other_before, 1, &writes), other_committed);
}

#[cfg(kani)]
#[kani::proof]
fn newest_committed_image_wins_redo() {
    let before: u8 = kani::any();
    let first: u8 = kani::any();
    let second: u8 = kani::any();
    let disk: u8 = kani::any();
    let writes = [
        Write { page: 0, committed: true, before, after: first },
        Write { page: 0, committed: true, before: first, after: second },
    ];
    assert_eq!(recover_page(disk, 0, &writes), second);
}
