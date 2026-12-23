pub fn combine(left: u64, right: u64) -> u64 {
    left.saturating_add(right)
}

#[cfg(test)]
mod tests {
    use super::combine;

    #[test]
    fn preserves_small_sum() {
        assert_eq!(combine(3, 4), 7);
    }
}
