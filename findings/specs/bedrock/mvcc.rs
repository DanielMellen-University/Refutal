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

fn retain_flags(versions: &[(u8, u8); 2], snapshots: [Option<u8>; 3]) -> [bool; 2] {
    let mut keep = [false; 2];
    for snapshot in snapshots.into_iter().flatten() {
        if let Some(index) = versions.iter().position(|(replaced, _)| *replaced > snapshot) {
            keep[index] = true;
        }
    }
    keep
}

#[cfg(kani)]
#[kani::proof]
fn collection_preserves_every_active_snapshot_read() {
    let first: u8 = kani::any();
    let second: u8 = kani::any();
    let disk: u8 = kani::any();
    let live0: bool = kani::any();
    let live1: bool = kani::any();
    let live2: bool = kani::any();
    let versions = [(1, first), (2, second)];
    let snapshots = [live0.then_some(0), live1.then_some(1), live2.then_some(2)];
    let keep = retain_flags(&versions, snapshots);
    let mut retained = [(0, 0); 2];
    let mut count = 0;
    for (version, keep) in versions.into_iter().zip(keep) {
        if keep {
            retained[count] = version;
            count += 1;
        }
    }
    for ts in snapshots.into_iter().flatten() {
        assert_eq!(read_page(&versions, ts, None, disk), read_page(&retained[..count], ts, None, disk));
    }
    assert_eq!(keep, [live0, live1]);
}

#[cfg(kani)]
#[kani::proof]
fn unrelated_commits_leave_the_page_snapshot_unchanged() {
    let initial: u8 = kani::any();
    let changed: u8 = kani::any();
    let latest: u8 = kani::any();
    let ts: u8 = kani::any();
    kani::assume(ts <= 4);
    // Commits 1 and 3 changed other pages. Only 2 and 4 replaced this one.
    let versions = [(2, initial), (4, changed)];
    let expected = match ts {
        0 | 1 => initial,
        2 | 3 => changed,
        _ => latest,
    };
    assert_eq!(read_page(&versions, ts, None, latest), expected);
}
