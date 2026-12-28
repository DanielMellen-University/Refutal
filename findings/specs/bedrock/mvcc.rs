// Standalone model of src/mvcc.rs, not a build of the Bedrock crate.
// A byte represents a whole page image; the stamp is its replacement commit.
fn read_page(versions: &[(u8, u8)], ts: u8, pending: Option<u8>, disk: u8) -> u8 {
    for &(replaced, image) in versions {
        if replaced > ts {
            return image;
        }
    }
    pending.unwrap_or(disk)
}

#[cfg(kani)]
#[kani::proof]
fn older_snapshot_selects_first_newer_version() {
    let initial: u8 = kani::any();
    let intermediate: u8 = kani::any();
    let disk: u8 = kani::any();
    let versions = [(1, initial), (2, intermediate)];
    assert_eq!(read_page(&versions, 0, None, disk), initial);
    assert_eq!(read_page(&versions, 1, None, disk), intermediate);
    assert_eq!(read_page(&versions, 2, None, disk), disk);
}

#[cfg(kani)]
#[kani::proof]
fn pending_image_hides_an_uncommitted_overwrite() {
    let first: u8 = kani::any();
    let latest_commit: u8 = kani::any();
    let uncommitted_disk: u8 = kani::any();
    let versions = [(1, first)];
    assert_eq!(read_page(&versions, 0, Some(latest_commit), uncommitted_disk), first);
    assert_eq!(read_page(&versions, 1, Some(latest_commit), uncommitted_disk), latest_commit);
    assert_eq!(read_page(&[], 1, Some(latest_commit), uncommitted_disk), latest_commit);
}
