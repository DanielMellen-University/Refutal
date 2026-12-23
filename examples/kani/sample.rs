// Standalone arithmetic fixture; no dependencies and no target checkout.
#[cfg(kani)]
#[kani::proof]
fn sample_passes() {
    let sample: u8 = kani::any();
    kani::assume(sample <= 3);
    assert!(sample <= 3, "sample stays within the reviewed range");
}

#[cfg(kani)]
#[kani::proof]
fn sample_fails() {
    let sample: u8 = kani::any();
    kani::assume(sample <= 3);
    assert!(sample < 3, "sample must be below three");
}
