// Standalone model of src/recovery.rs, not a build of the Bedrock crate.
// A byte represents a whole page image. Valid records are assumed.
fn recover_one(disk: u8, committed: bool, before: u8, after: u8) -> u8 {
    let mut page = disk;
    if committed {
        page = after;
    }
    if !committed {
        page = before;
    }
    page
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
