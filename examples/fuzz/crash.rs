// Reads the input file named on the command line and aborts on "BUG!".
fn main() {
    let path = std::env::args().nth(1).expect("input path");
    let data = std::fs::read(path).expect("readable input");
    if data.windows(4).any(|w| w == b"BUG!") {
        std::process::abort();
    }
}
